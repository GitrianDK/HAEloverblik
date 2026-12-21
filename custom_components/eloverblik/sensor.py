"""Platform for Eloverblik sensor integration."""
import asyncio
from homeassistant.exceptions import HomeAssistantError
from datetime import datetime, timedelta
from typing import Optional
import logging
import pytz
from zoneinfo import ZoneInfo
import json
import os
from homeassistant.const import UnitOfEnergy
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    get_last_statistics,
)
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMetaData
)

DENMARK_TIMEZONE = ZoneInfo("Europe/Copenhagen")
try:
    from homeassistant.components.recorder.models import StatisticMeanType
except ImportError:  # Older Home Assistant versions
    StatisticMeanType = None
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.util import Throttle
from .__init__ import HassEloverblik, MIN_TIME_BETWEEN_STATISTICS_UPDATES
from .const import DOMAIN, CURRENCY_KRONER_PER_KILO_WATT_HOUR
from .models import TimeSeries
from .energy_statistics import cumulative_statistics, validate_complete_periods

_LOGGER = logging.getLogger(__name__)

# Version for logging
try:
    manifest_path = os.path.join(os.path.dirname(__file__), 'manifest.json')
    with open(manifest_path) as f:
        VERSION = json.load(f).get('version', 'unknown')
except Exception:
    VERSION = 'unknown'

async def async_setup_entry(hass: HomeAssistant, config: ConfigEntry, async_add_entities):
    """Set up the sensor platform."""
    eloverblik_clients = hass.data[DOMAIN][config.entry_id]
    
    # Support legacy single client format
    if not isinstance(eloverblik_clients, dict):
        eloverblik_clients = {eloverblik_clients.get_metering_point(): eloverblik_clients}

    sensors = []
    
    # Create sensors for each metering point
    for metering_point, eloverblik in eloverblik_clients.items():
        # Add metering point suffix to sensor names if multiple points
        suffix = f" {metering_point}" if len(eloverblik_clients) > 1 else ""
        
        sensors.append(EloverblikEnergy(f"Eloverblik Energy Total{suffix}", 'total', eloverblik))
        sensors.append(EloverblikEnergy(f"Eloverblik Energy Total (Year){suffix}", 'year_total', eloverblik))
        # Meter reading sensor removed - endpoint is deprecated
        for hour in range(1, 25):
            sensors.append(EloverblikEnergy(f"Eloverblik Energy {hour-1}-{hour}{suffix}", 'hour', eloverblik, hour))
        sensors.append(EloverblikTariff(f"Eloverblik Tariff Sum{suffix}", eloverblik))
        sensors.append(EloverblikStatistic(eloverblik, suffix))

    async_add_entities(sensors)
    registry = hass.data[DOMAIN].setdefault("_statistic_sensors", {})
    for sensor in sensors:
        if isinstance(sensor, EloverblikStatistic):
            registry[sensor._hass_eloverblik.get_metering_point()] = sensor


class EloverblikEnergy(SensorEntity):
    """Representation of an energy sensor for Eloverblik.
    
    Can represent hourly energy consumption, daily total, or yearly total.
    """

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, name: str, sensor_type: str, client: HassEloverblik, hour: int = None):
        """Initialize the energy sensor.
        
        Args:
            name: Name of the sensor
            sensor_type: Type of sensor ('hour', 'total', or 'year_total')
            client: HassEloverblik client instance
            hour: Hour number (1-24) if sensor_type is 'hour'
        """
        self._attr_name = name
        self._data_date = None
        self._data = client
        self._hour = hour
        self._sensor_type = sensor_type

        if sensor_type == 'hour':
            self._attr_unique_id = f"{self._data.get_metering_point()}-{hour}"
        elif sensor_type == 'total':
            self._attr_unique_id = f"{self._data.get_metering_point()}-total"
        elif sensor_type == 'year_total':
            self._attr_unique_id = f"{self._data.get_metering_point()}-year-total"
        else:
            raise ValueError(f"Unexpected sensor_type: {sensor_type}.")

    @property
    def extra_state_attributes(self):
        """Return state attributes."""
        attributes = {
            'Metering date': self._data_date,
            'metering_date': self._data_date
        }
        
        # Add metering point information
        mp_info = self._data.get_metering_point_info()
        attributes.update(mp_info)
        
        return attributes

    async def async_update(self):
        """Fetch new state data for the sensor.
        This is the only method that should fetch new data for Home Assistant.
        """
        await self.hass.async_add_executor_job(self._data.update_energy)

        self._data_date = self._data.get_data_date()

        if self._sensor_type == 'hour':
            self._attr_native_value = self._data.get_usage_hour(self._hour)
        elif self._sensor_type == 'total':
            self._attr_native_value = self._data.get_total_day()
        elif self._sensor_type == 'year_total':
            self._attr_native_value = self._data.get_total_year()
        else:
            raise ValueError(f"Unexpected sensor_type: {self._sensor_type}.")

class EloverblikTariff(SensorEntity):
    """Representation of a tariff sensor.
    
    Shows the current electricity tariff (price per kWh) including all charges.
    """

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = CURRENCY_KRONER_PER_KILO_WATT_HOUR
    # No state_class for monetary sensors - they are instantaneous values

    def __init__(self, name: str, client: HassEloverblik):
        """Initialize the tariff sensor.
        
        Args:
            name: Name of the sensor
            client: HassEloverblik client instance
        """
        self._attr_name = name
        self._data = client
        self._data_hourly_tariff_sums = [0] * 24
        self._attr_unique_id = f"{self._data.get_metering_point()}-tariff-sum"

    @property
    def extra_state_attributes(self):
        """Return state attributes."""
        attributes = {
            "hourly": [self._data_hourly_tariff_sums[i] for i in range(24)]
        }
        return attributes

    async def async_update(self):
        """Fetch new state data for the sensor.
        This is the only method that should fetch new data for Home Assistant.
        """
        await self.hass.async_add_executor_job(self._data.update_tariffs)

        self._data_hourly_tariff_sums = [self._data.get_tariff_sum_hour(h) for h in range(1, 25)]
        self._attr_native_value = self._data_hourly_tariff_sums[datetime.now().hour]


class EloverblikStatistic(SensorEntity):
    """This class handles the total energy of the meter,
    and imports it as long term statistics from Eloverblik.
    
    This sensor provides cumulative energy consumption data that can be used
    in Home Assistant's Energy Dashboard and for creating energy consumption curves.
    The data is automatically imported into long-term statistics for historical tracking.
    """

    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_device_class = SensorDeviceClass.ENERGY
    # Deliberately NO state_class: the long-term statistics for this entity are
    # imported from Eloverblik via async_import_statistics. If the entity also
    # has a state_class, the recorder compiles its own hourly statistics from
    # the entity state (0 until the first import), which resets the imported
    # total to 0 and blocks further imports because the recorder-written
    # statistic always looks "fresh" to _async_update_statistics.

    def __init__(self, hass_eloverblik: HassEloverblik, suffix: str = ""):
        self._attr_name = f"Eloverblik Energy Statistic{suffix}"
        self._attr_unique_id = f"{hass_eloverblik.get_metering_point()}-statistic"
        self._hass_eloverblik = hass_eloverblik
        self._statistic_id = f"{DOMAIN}:{hass_eloverblik.get_metering_point()}_energy"
        self._last_total: Optional[float] = None
        self._statistics_lock = asyncio.Lock()

    async def async_will_remove_from_hass(self) -> None:
        """Unregister the live sensor without deleting its external statistics."""
        registry = self.hass.data.get(DOMAIN, {}).get("_statistic_sensors", {})
        meter = self._hass_eloverblik.get_metering_point()
        if registry.get(meter) is self:
            registry.pop(meter, None)

    async def async_reset_statistics(self) -> None:
        """Preflight historical data before clearing and rebuilding this statistic."""
        async with self._statistics_lock:
            recorder = get_instance(self.hass)
            await recorder.async_block_till_done()

            local_today = datetime.now(DENMARK_TIMEZONE).date()
            from_date = datetime(local_today.year - 1, 1, 1)
            to_date = datetime.combine(
                local_today - timedelta(days=2), datetime.min.time()
            )
            if from_date >= to_date:
                raise HomeAssistantError("Invalid historical import date range")

            # Fetch and validate before deleting any existing statistics.
            # Only explicit resets bypass the six-hour client throttle.
            _LOGGER.info(
                "Eloverblik reset preflight: from=%s to=%s", from_date, to_date
            )
            try:
                data = await self.hass.async_add_executor_job(
                    self._hass_eloverblik.get_hourly_data_unthrottled,
                    from_date,
                    to_date,
                )
            except Exception as err:
                _LOGGER.exception("Eloverblik reset preflight failed")
                raise HomeAssistantError(
                    "Historical fetch failed; existing statistics were preserved"
                ) from err

            valid_series = [
                series for series in (data or {}).values()
                if series.data_date is not None and series._metering_data
            ]
            point_count = sum(len(series._metering_data) for series in valid_series)
            if point_count == 0:
                raise HomeAssistantError(
                    "No hourly data returned; existing statistics were preserved"
                )
            _LOGGER.info(
                "Eloverblik reset preflight succeeded: %s series, %s hourly points",
                len(valid_series), point_count,
            )

            # Validate actual timestamped rows before deleting existing data.
            try:
                rows = self._build_statistics(data, None)
                unique_hours = set()
                for series in data.values():
                    unique_hours.update(
                        stamp for stamp, _ in validate_complete_periods(
                            series._hourly_periods
                        )
                    )
                if not rows or len(rows) != len(unique_hours):
                    raise ValueError("Missing hourly measurements in historical data")
            except (ValueError, KeyError, TypeError) as err:
                raise HomeAssistantError(
                    "Invalid historical timestamps; existing statistics were preserved"
                ) from err

            # Queue ordering guarantees the clear completes before the import.
            recorder.async_clear_statistics([self._statistic_id])
            await recorder.async_block_till_done()
            self._last_total = None
            self._attr_native_value = None
            self.async_write_ha_state()
            _LOGGER.warning(
                "Cleared Eloverblik external statistics for %s", self._statistic_id
            )
            try:
                await self._insert_statistics(data, None)
                await recorder.async_block_till_done()
                last = await self._get_last_stat(self.hass)
            except Exception as err:
                _LOGGER.exception("Eloverblik statistics rebuild failed")
                raise HomeAssistantError(
                    "Statistics were cleared but the rebuild failed; "
                    "reload Eloverblik to retry the normal import"
                ) from err

            if last is None:
                raise HomeAssistantError(
                    "Statistics import was queued but no committed statistics "
                    "were found; reload Eloverblik to retry"
                )
            self._last_total = last["sum"]
            self._attr_native_value = self._last_total
            self.async_write_ha_state()
            _LOGGER.info(
                "Eloverblik reset complete: %s hourly points submitted for %s",
                point_count, self._statistic_id,
            )

    @Throttle(MIN_TIME_BETWEEN_STATISTICS_UPDATES)  # Update every 6 hours
    async def _async_update_statistics(self):
        """Serialize imports and read the last committed statistic under the lock."""
        async with self._statistics_lock:
            recorder = get_instance(self.hass)
            await recorder.async_block_till_done()
            last_stat = await self._get_last_stat(self.hass)
            if last_stat is not None:
                last_update_time = datetime.fromtimestamp(last_stat["start"], tz=pytz.utc)
                if datetime.now(pytz.utc) - last_update_time < timedelta(hours=6):
                    return
            await self._update_data(last_stat)
            # External imports are queued. Wait before a subsequent lookup.
            await recorder.async_block_till_done()

    async def async_update(self):
        """Update the sensor - triggers statistics update if needed."""
        # Call the throttled statistics update (will only run if throttling allows)
        await self._async_update_statistics()
        
        # Always update sensor value from last statistic for real-time display
        last_stat = await self._get_last_stat(self.hass)
        if last_stat is not None:
            self._last_total = last_stat["sum"]
            self._attr_native_value = self._last_total
        elif self._last_total is not None:
            # Keep showing last known value if statistics exist but query failed
            self._attr_native_value = self._last_total

    async def _update_data(self, last_stat: StatisticData, *, force: bool = False):
        """Update statistics data from Eloverblik.
        
        Fetches data from the last recorded point up to now (minus 2 days delay).
        """
        if last_stat is None:
            # If no previous data, import from start of last year
            local_now = datetime.now(DENMARK_TIMEZONE)
            from_date = datetime(local_now.year - 1, 1, 1)
        else:
            # Start from the hour after the last recorded statistic
            # Add 1 hour to avoid duplicates
            from_date = pytz.utc.localize(datetime.utcfromtimestamp(last_stat["start"])) + timedelta(hours=1)

        # Data is typically 1-3 days delayed, so only fetch up to 2 days ago.
        # The API uses Danish calendar dates; keep the latest statistic aware
        # so the API client can convert it across midnight correctly.
        local_today = datetime.now(DENMARK_TIMEZONE).date()
        to_date = datetime.combine(
            local_today - timedelta(days=2), datetime.min.time()
        )
        
        # Don't fetch if from_date is too recent
        if from_date.date() >= to_date.date():
            _LOGGER.debug(f"[v{VERSION}] No new data available yet (data is delayed by 1-3 days)")
            return

        _LOGGER.debug(f"[v{VERSION}] Fetching hourly data from {from_date} to {to_date}")
        
        # Explicit resets must bypass the client's six-hour throttle.
        # Scheduled updates continue using the throttled method.
        fetch_hourly = (
            self._hass_eloverblik.get_hourly_data_unthrottled
            if force else self._hass_eloverblik.get_hourly_data
        )
        _LOGGER.info(
            "Eloverblik hourly fetch: from=%s to=%s forced=%s",
            from_date, to_date, force,
        )
        data = await self.hass.async_add_executor_job(
            fetch_hourly,
            from_date,
            to_date)

        if data is not None and len(data) > 0:
            await self._insert_statistics(data, last_stat)
            _LOGGER.info(f"[v{VERSION}] Imported {len(data)} time series periods to statistics")
        else:
            _LOGGER.debug(f"[v{VERSION}] No data was returned from Eloverblik")

    def _build_statistics(self, data, last_stat):
        """Validate and build rows without writing to Recorder."""
        last_start = (
            datetime.fromtimestamp(last_stat["start"], tz=pytz.utc)
            if last_stat is not None else None
        )
        return cumulative_statistics(
            (series.get_hourly_points() for series in data.values()),
            last_start,
            last_stat["sum"] if last_stat is not None else 0,
        )

    async def _insert_statistics(
        self,
        data: dict[datetime, TimeSeries],
        last_stat: StatisticData):

        statistics = self._build_statistics(data, last_stat)

        metadata = StatisticMetaData(
            name=self._attr_name,
            source=DOMAIN,
            statistic_id=self._statistic_id,
            unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
            has_mean=False,
            has_sum=True,
        )
        if StatisticMeanType is not None:
            # Required from Home Assistant 2026.11 (replaces has_mean)
            metadata["mean_type"] = StatisticMeanType.NONE
            metadata["unit_class"] = "energy"

        if len(statistics) > 0:
            async_add_external_statistics(self.hass, metadata, statistics)
            # Update sensor value to latest total for real-time display
            if statistics:
                self._last_total = statistics[-1]["sum"]
                self._attr_native_value = self._last_total

    async def _get_last_stat(self, hass: HomeAssistant) -> StatisticData:
        last_stats = await get_instance(hass).async_add_executor_job(
            get_last_statistics, hass, 1, self._statistic_id, True, {"sum"}
        )

        if self._statistic_id in last_stats and len(last_stats[self._statistic_id]) > 0:
            return last_stats[self._statistic_id][0]
        else:
            return None
