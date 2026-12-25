"""Sensors that show statistics."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from ...entity import PiHoleEntity
from ..summary import PiHoleSummary


@dataclass(frozen=True, kw_only=True)
class PiHoleStatisticEntityDescription(SensorEntityDescription):
    """Describes a statistic."""

    value_fn: Callable[[PiHoleSummary], float]
    last_reset_fn: Callable[[PiHoleSummary], datetime] | None = None
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT


STATISTIC_SENSORS = (
    PiHoleStatisticEntityDescription(
        key="active_clients",
        translation_key="active_clients",
        native_unit_of_measurement="clients",
        icon="mdi:devices",
        value_fn=lambda summary: summary.clients.active,
    ),
    PiHoleStatisticEntityDescription(
        key="total_clients",
        translation_key="total_clients",
        native_unit_of_measurement="clients",
        icon="mdi:devices",
        value_fn=lambda summary: summary.clients.total,
    ),
    PiHoleStatisticEntityDescription(
        key="total_queries",
        translation_key="total_queries",
        native_unit_of_measurement="queries",
        value_fn=lambda summary: summary.queries.total,
    ),
    PiHoleStatisticEntityDescription(
        key="blocked_queries",
        translation_key="blocked_queries",
        native_unit_of_measurement="queries",
        icon="mdi:close-octagon-outline",
        value_fn=lambda summary: summary.queries.blocked,
    ),
    PiHoleStatisticEntityDescription(
        key="blocked_percentage",
        translation_key="blocked_percentage",
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:close-octagon-outline",
        suggested_display_precision=2,
        value_fn=lambda summary: summary.queries.percent_blocked,
    ),
    PiHoleStatisticEntityDescription(
        key="forwarded_queries",
        translation_key="forwarded_queries",
        native_unit_of_measurement="queries",
        icon="mdi:forwardburger",
        value_fn=lambda summary: summary.queries.forwarded,
    ),
    PiHoleStatisticEntityDescription(
        key="gravity_statistics",
        translation_key="gravity_statistics",
        native_unit_of_measurement="domains",
        icon="mdi:domain",
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda summary: summary.gravity.domains_being_blocked,
        last_reset_fn=lambda summary: dt_util.utc_from_timestamp(
            summary.gravity.last_update
        ),
    ),
)


class PiHoleStatisticSensor(PiHoleEntity, SensorEntity):
    """Sensor that shows a statistic."""

    entity_description: PiHoleStatisticEntityDescription

    @callback
    def _update_attributes(self) -> None:
        """Update the value."""
        statistics = self.coordinator.data.statistics
        self._attr_native_value = self.entity_description.value_fn(statistics)
        if self.entity_description.last_reset_fn:
            self._attr_last_reset = self.entity_description.last_reset_fn(statistics)
