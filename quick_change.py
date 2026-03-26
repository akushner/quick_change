from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping, Sequence

import cadquery as cq
from cadquery import exporters


PROFILE_FILE_NAME = "toy_profiles.json"
CONFIG_FILE_NAME = "build_config.json"
CLINCHER_LABEL_DEPTH_MM = 0.8
CLINCHER_LABEL_TOP_FACE_HEIGHT_SCALE = 0.24
CLINCHER_LABEL_TOP_FACE_WIDTH_SCALE = 0.34
CLINCHER_LABEL_TOP_FACE_Y_OFFSET_RATIO = 0.28
TEXT_INSERT_BACKER_MARGIN_MM = 0.6
TEXT_INSERT_BACKER_FACE_INSET_MM = 0.10
TEXT_INSERT_MIN_SOLID_VOLUME_MM3 = 1e-4
TEXT_INSERT_FONT = "Arial"
HARNESS_LABEL_CENTER_Y_RATIO = 5.0 / 6.0
HARNESS_LABEL_LINE_SPACING_RATIO = 1.12
HARNESS_LABEL_BOUNDARY_MARGIN_MM = 1.0
HARNESS_LABEL_FONT = "Arial Rounded MT Bold"
HARNESS_LABEL_FONT_KIND = "regular"
HARNESS_LABEL_HIDDEN_BRIDGE_DEPTH_MM = 0.20
HARNESS_LABEL_GLYPH_BRIDGE_BOTTOM_INSET_MM = 0.05
HARNESS_LABEL_GLYPH_BRIDGE_HEIGHT_MM = 0.45
HARNESS_LABEL_GLYPH_BRIDGE_WIDTH_MM = 0.8
HARNESS_LABEL_GLYPH_BRIDGE_OVERLAP_MM = 0.20
HARNESS_LABEL_INTERLINE_BRIDGE_WIDTH_MM = 0.6
CLINCHER_STYLES = ("organic_buttress", "legacy_rectangular")
PART_EXPORT_ORDER = (
    "harness_plate",
    "vac_u_lock_adapter",
    "clincher_bottom_cradle",
    "clincher_top_lock",
    "mock_toy",
)
PART_NAME_ALIASES = {
    "stem_adapter": "vac_u_lock_adapter",
    "vac_u_lock_stem_adapter": "vac_u_lock_adapter",
}
PART_CLI_CHOICES = ("all",) + PART_EXPORT_ORDER + tuple(PART_NAME_ALIASES)


@dataclass(frozen=True)
class HarnessConfig:
    length: float = 125.0
    floor_z: float = 5.0
    wall_top_z: float = 10.0
    boss_top_z: float = 15.0
    bottom_width: float = 60.0
    top_width: float = 80.0
    rail_width: float = 7.5
    dovetail_horizontal: float = 5.0
    track_start_y: float = 7.5
    boss_length: float = 15.0
    pin_hole_diameter: float = 6.0
    pin_hole_y: float | None = None
    pin_hole_z: float = 8.0
    slot_width: float = 2.5
    slot_length: float = 25.0
    slot_outer_offset: float = 2.5
    slot_margin_y: float = 10.0
    lower_slot_center_y: float | None = None
    upper_slot_center_y: float | None = None
    corner_fillet_radius: float = 3.0
    top_fillet_radius: float = 2.0


@dataclass(frozen=True)
class HarnessORingBossConfig:
    enabled: bool = True
    center_y: float | None = None
    boss_width: float = 10.0
    boss_length: float = 10.0
    top_z_offset: float = 0.0
    fillet_radius: float = 2.0
    groove_diameter: float = 4.0
    groove_depth: float = 6.0
    groove_center_offset_x: float = 3.0


@dataclass(frozen=True)
class HarnessLabelConfig:
    enabled: bool = True
    line1: str = "Marlo's"
    line2: str = "XXXXX"
    font_size: float = 8.0
    depth: float = 0.8


@dataclass(frozen=True)
class AdapterConfig:
    side_clearance: float = 0.15
    pin_gap: float = 1.0


@dataclass(frozen=True)
class ClincherConfig:
    style: str = "organic_buttress"
    top_z: float | None = None
    contact_ring_height: float = 10.0
    top_half_width: float = 30.0
    top_half_length: float = 38.0
    shoulder_z: float = 24.0
    shoulder_half_width: float = 42.0
    shoulder_half_length: float = 46.0
    top_fillet_radius: float = 0.0
    legacy_top_half_width: float = 36.0
    legacy_top_fillet_radius: float = 2.5
    toy_center_y: float | None = None
    split_y: float | None = None


@dataclass(frozen=True)
class VacULockAdapterConfig:
    side_clearance: float = 0.20
    pin_gap: float = 2.0
    z_clearance: float = 0.10
    weld_embed: float = 0.5
    dome_radius: float = 15.0
    dome_y_pct: float = 0.66
    pitch_deg: float = -15.0
    embed_depth: float = 3.0
    stem_length: float = 65.0
    shaft_diameter: float = 12.0
    base_diameter: float = 16.0
    base_collar_height: float = 2.0
    base_transition_height: float = 8.0
    lobe_diameter: float = 25.0
    lower_lobe_center_z: float = 30.0
    lower_lobe_length: float = 14.0
    tip_lobe_length: float = 18.0


@dataclass(frozen=True)
class BuildSettings:
    track_overshoot_y: float = 20.0
    track_clearance_epsilon: float = 0.1
    track_clearance_height: float = 20.0
    slot_cut_height: float = 50.0
    pin_hole_cut_length: float = 200.0
    toy_cutter_bottom_pad: float = 1.0
    toy_cutter_top_pad: float = 5.0
    preview_gap: float = 20.0


@dataclass(frozen=True)
class BuildConfig:
    harness: HarnessConfig = field(default_factory=HarnessConfig)
    harness_o_ring_boss: HarnessORingBossConfig = field(
        default_factory=HarnessORingBossConfig
    )
    harness_label: HarnessLabelConfig = field(default_factory=HarnessLabelConfig)
    adapter: AdapterConfig = field(default_factory=AdapterConfig)
    clincher: ClincherConfig = field(default_factory=ClincherConfig)
    vac_u_lock_adapter: VacULockAdapterConfig = field(default_factory=VacULockAdapterConfig)
    build: BuildSettings = field(default_factory=BuildSettings)

    @property
    def width_delta(self) -> float:
        return (self.harness.top_width - self.harness.bottom_width) / 2.0

    @property
    def wall_angle_deg(self) -> float:
        return math.degrees(math.atan(self.width_delta / self.harness.length))

    @property
    def track_vertical(self) -> float:
        return self.harness.wall_top_z - self.harness.floor_z

    @property
    def pin_hole_y(self) -> float:
        if self.harness.pin_hole_y is not None:
            return self.harness.pin_hole_y
        return self.harness.length - (self.harness.boss_length / 2.0)

    @property
    def lower_slot_center_y(self) -> float:
        if self.harness.lower_slot_center_y is not None:
            return self.harness.lower_slot_center_y
        return self.harness.slot_margin_y + (self.harness.slot_length / 2.0)

    @property
    def upper_slot_center_y(self) -> float:
        if self.harness.upper_slot_center_y is not None:
            return self.harness.upper_slot_center_y
        return (
            self.harness.length
            - self.harness.boss_length
            - self.harness.slot_margin_y
            - (self.harness.slot_length / 2.0)
        )

    @property
    def harness_o_ring_boss_center_y(self) -> float:
        if self.harness_o_ring_boss.center_y is not None:
            return self.harness_o_ring_boss.center_y
        return (self.lower_slot_center_y + self.upper_slot_center_y) / 2.0

    @property
    def harness_o_ring_boss_start_y(self) -> float:
        return self.harness_o_ring_boss_center_y - (
            self.harness_o_ring_boss.boss_length / 2.0
        )

    @property
    def harness_o_ring_boss_end_y(self) -> float:
        return self.harness_o_ring_boss_center_y + (
            self.harness_o_ring_boss.boss_length / 2.0
        )

    @property
    def harness_o_ring_boss_top_z(self) -> float:
        return (
            self.harness_top_z_at(self.harness_o_ring_boss_center_y)
            + self.harness_o_ring_boss.top_z_offset
        )

    @property
    def adapter_start_y(self) -> float:
        return self.harness.track_start_y

    @property
    def adapter_end_y(self) -> float:
        return (
            self.pin_hole_y
            - (self.harness.pin_hole_diameter / 2.0)
            - self.adapter.pin_gap
        )

    def adapter_end_y_for_pin_gap(self, pin_gap: float) -> float:
        return self.pin_hole_y - (self.harness.pin_hole_diameter / 2.0) - pin_gap

    def balanced_adapter_center_y(self) -> float:
        start_y = self.adapter_start_y
        end_y = self.adapter_end_y
        half_width_start = self.track_roof_x(start_y) - self.adapter.side_clearance
        half_width_end = self.track_roof_x(end_y) - self.adapter.side_clearance
        slope = (half_width_end - half_width_start) / (end_y - start_y)
        intercept = half_width_start - (slope * start_y)

        if math.isclose(slope, 0.0, abs_tol=1e-9):
            return (start_y + end_y) / 2.0

        def antiderivative(y_value: float) -> float:
            return (0.5 * slope * y_value * y_value) + (intercept * y_value)

        target = (antiderivative(start_y) + antiderivative(end_y)) / 2.0
        discriminant = (intercept * intercept) + (2.0 * slope * target)
        return (-intercept + math.sqrt(discriminant)) / slope

    @property
    def toy_center_y(self) -> float:
        if self.clincher.toy_center_y is not None:
            return self.clincher.toy_center_y
        return self.balanced_adapter_center_y()

    @property
    def split_y(self) -> float:
        if self.clincher.split_y is not None:
            return self.clincher.split_y
        return self.toy_center_y

    def clincher_top_z(self, profile: "ToyProfile") -> float:
        if self.clincher.top_z is not None:
            return self.clincher.top_z
        return self.harness.floor_z + profile.neck_height + self.clincher.contact_ring_height

    @property
    def vac_u_lock_adapter_end_y(self) -> float:
        return self.adapter_end_y_for_pin_gap(self.vac_u_lock_adapter.pin_gap)

    @property
    def vac_u_lock_adapter_roof_z(self) -> float:
        return self.track_vertical - self.vac_u_lock_adapter.z_clearance

    @property
    def vac_u_lock_weld_z(self) -> float:
        return self.vac_u_lock_adapter_roof_z - self.vac_u_lock_adapter.weld_embed

    def outer_x(self, y_value: float) -> float:
        return (self.harness.bottom_width / 2.0) + (
            self.width_delta * (y_value / self.harness.length)
        )

    def track_floor_x(self, y_value: float) -> float:
        return self.outer_x(y_value) - self.harness.rail_width

    def track_roof_x(self, y_value: float) -> float:
        return self.track_floor_x(y_value) - self.harness.dovetail_horizontal

    def harness_top_z_at(self, y_value: float) -> float:
        rear_boss_start_y = self.harness.length - self.harness.boss_length
        if y_value >= rear_boss_start_y:
            return self.harness.boss_top_z
        return self.harness.wall_top_z

    def validate(self) -> None:
        if self.harness.length <= 0:
            raise ValueError("Harness length must be positive.")
        if self.harness.bottom_width <= 0 or self.harness.top_width <= 0:
            raise ValueError("Harness bottom_width and top_width must be positive.")
        if self.harness.slot_width <= 0 or self.harness.slot_length <= 0:
            raise ValueError("Harness slot_width and slot_length must be positive.")
        if self.harness.slot_length < self.harness.slot_width:
            raise ValueError("Harness slot_length must be at least slot_width for rounded slots.")
        if self.harness.slot_outer_offset < 0 or self.harness.slot_margin_y < 0:
            raise ValueError("Harness slot_outer_offset and slot_margin_y must be non-negative.")
        if self.harness.corner_fillet_radius < 0:
            raise ValueError("Harness corner_fillet_radius must be non-negative.")
        if self.track_vertical <= 0:
            raise ValueError("Harness wall_top_z must be above floor_z.")
        if self.harness_label.enabled:
            if self.harness_label.font_size <= 0:
                raise ValueError("Harness label font_size must be positive.")
            if self.harness_label.depth <= 0:
                raise ValueError("Harness label depth must be positive.")
            if self.harness_label.depth >= self.track_vertical:
                raise ValueError("Harness label depth must stay below the dovetail roof.")
        if self.pin_hole_y <= self.adapter_start_y:
            raise ValueError("Pin hole must sit behind the track start.")
        if self.adapter_end_y <= self.adapter_start_y:
            raise ValueError(
                "Adapter length collapsed. Reduce pin gap or increase harness length."
            )
        if self.vac_u_lock_adapter_end_y <= self.adapter_start_y:
            raise ValueError(
                "Vac-u-lock adapter length collapsed. Reduce its pin_gap or increase harness length."
            )
        if self.upper_slot_center_y <= self.lower_slot_center_y:
            raise ValueError("Slot layout is invalid for the current harness dimensions.")
        if not (self.adapter_start_y < self.toy_center_y < self.adapter_end_y):
            raise ValueError("Clincher center must sit within the adapter length.")
        if not (self.adapter_start_y < self.split_y < self.adapter_end_y):
            raise ValueError("Clincher split must sit within the adapter length.")
        if self.clincher.style not in CLINCHER_STYLES:
            raise ValueError(
                f"Clincher style must be one of {', '.join(CLINCHER_STYLES)}."
            )
        if self.clincher.top_half_width <= 0 or self.clincher.top_half_length <= 0:
            raise ValueError("Organic clincher top dimensions must be positive.")
        if (
            self.clincher.shoulder_half_width <= 0
            or self.clincher.shoulder_half_length <= 0
            or self.clincher.legacy_top_half_width <= 0
        ):
            raise ValueError("Clincher cross-section dimensions must be positive.")
        if self.clincher.contact_ring_height <= 0:
            raise ValueError("contact_ring_height must be positive.")
        if self.harness_o_ring_boss.boss_width <= 0:
            raise ValueError("Harness o-ring boss_width must be positive.")
        if self.harness_o_ring_boss.boss_length <= 0:
            raise ValueError("Harness o-ring boss_length must be positive.")
        if self.harness_o_ring_boss.top_z_offset > 0:
            raise ValueError("Harness o-ring top_z_offset must be non-positive.")
        if self.harness_o_ring_boss.fillet_radius < 0:
            raise ValueError("Harness o-ring fillet_radius must be non-negative.")
        if self.harness_o_ring_boss.groove_diameter <= 0:
            raise ValueError("Harness o-ring groove_diameter must be positive.")
        if self.harness_o_ring_boss.groove_depth <= 0:
            raise ValueError("Harness o-ring groove_depth must be positive.")
        if self.harness_o_ring_boss_start_y < 0 or self.harness_o_ring_boss_end_y > self.harness.length:
            raise ValueError("Harness o-ring boss must fit within the harness length.")

        lower_slot_end_y = self.lower_slot_center_y + (self.harness.slot_length / 2.0)
        upper_slot_start_y = self.upper_slot_center_y - (self.harness.slot_length / 2.0)
        if self.harness_o_ring_boss_start_y < lower_slot_end_y:
            raise ValueError("Harness o-ring boss overlaps the lower webbing slot.")
        if self.harness_o_ring_boss_end_y > upper_slot_start_y:
            raise ValueError("Harness o-ring boss overlaps the upper webbing slot.")
        if (
            self.harness_top_z_at(self.harness_o_ring_boss_start_y)
            != self.harness_top_z_at(self.harness_o_ring_boss_end_y)
        ):
            raise ValueError(
                "Harness o-ring boss cannot cross the rear harness height transition."
            )
        if self.harness_o_ring_boss_top_z <= 0:
            raise ValueError("Harness o-ring top_z_offset lowers the boss below the build plane.")
        if self.harness_o_ring_boss.groove_depth >= self.harness_o_ring_boss_top_z:
            raise ValueError(
                "Harness o-ring groove_depth must be less than the resolved boss top height."
            )

        groove_radius = self.harness_o_ring_boss.groove_diameter / 2.0
        if self.harness_o_ring_boss.groove_center_offset_x <= groove_radius:
            raise ValueError(
                "Harness o-ring groove_center_offset_x must leave material at the harness side."
            )
        if (
            self.harness_o_ring_boss.groove_center_offset_x + groove_radius
            >= self.harness_o_ring_boss.boss_width
        ):
            raise ValueError(
                "Harness o-ring groove_center_offset_x places the groove beyond the boss width."
            )
        if self.harness_o_ring_boss.fillet_radius > min(
            self.harness_o_ring_boss.boss_width / 2.0,
            self.harness_o_ring_boss.boss_length / 2.0,
            self.harness_o_ring_boss_top_z / 2.0,
        ):
            raise ValueError("Harness o-ring fillet_radius is too large for the boss size.")
        if self.vac_u_lock_adapter.side_clearance < 0:
            raise ValueError("Vac-u-lock side_clearance must be non-negative.")
        if self.vac_u_lock_adapter.pin_gap < 0:
            raise ValueError("Vac-u-lock pin_gap must be non-negative.")
        if not 0 < self.vac_u_lock_adapter.dome_y_pct < 1:
            raise ValueError("Vac-u-lock dome_y_pct must be between 0 and 1.")
        if self.vac_u_lock_adapter.z_clearance < 0:
            raise ValueError("Vac-u-lock z_clearance must be non-negative.")
        if self.vac_u_lock_adapter_roof_z <= 0:
            raise ValueError("Vac-u-lock roof_z must remain above zero.")
        if self.vac_u_lock_adapter.embed_depth < 0:
            raise ValueError("Vac-u-lock embed_depth must be non-negative.")
        if self.vac_u_lock_adapter.weld_embed < 0:
            raise ValueError("Vac-u-lock weld_embed must be non-negative.")
        if self.vac_u_lock_adapter.stem_length <= 0:
            raise ValueError("Vac-u-lock stem_length must be positive.")
        if self.vac_u_lock_adapter.shaft_diameter <= 0:
            raise ValueError("Vac-u-lock shaft_diameter must be positive.")
        if self.vac_u_lock_adapter.base_diameter <= 0:
            raise ValueError("Vac-u-lock base_diameter must be positive.")
        if self.vac_u_lock_adapter.base_diameter < self.vac_u_lock_adapter.shaft_diameter:
            raise ValueError("Vac-u-lock base_diameter must be at least shaft_diameter.")
        if self.vac_u_lock_adapter.base_collar_height < 0:
            raise ValueError("Vac-u-lock base_collar_height must be non-negative.")
        if self.vac_u_lock_adapter.base_transition_height < self.vac_u_lock_adapter.base_collar_height:
            raise ValueError(
                "Vac-u-lock base_transition_height must be at least base_collar_height."
            )
        if self.vac_u_lock_adapter.lobe_diameter <= self.vac_u_lock_adapter.shaft_diameter:
            raise ValueError("Vac-u-lock lobe_diameter must exceed shaft_diameter.")
        if self.vac_u_lock_adapter.lower_lobe_length <= 0:
            raise ValueError("Vac-u-lock lower_lobe_length must be positive.")
        if self.vac_u_lock_adapter.tip_lobe_length <= 0:
            raise ValueError("Vac-u-lock tip_lobe_length must be positive.")

        lower_lobe_start_z = (
            self.vac_u_lock_adapter.lower_lobe_center_z
            - (self.vac_u_lock_adapter.lower_lobe_length / 2.0)
        )
        lower_lobe_end_z = (
            self.vac_u_lock_adapter.lower_lobe_center_z
            + (self.vac_u_lock_adapter.lower_lobe_length / 2.0)
        )
        tip_lobe_start_z = (
            self.vac_u_lock_adapter.stem_length
            - self.vac_u_lock_adapter.tip_lobe_length
        )
        if lower_lobe_start_z <= self.vac_u_lock_adapter.base_transition_height:
            raise ValueError(
                "Vac-u-lock lower_lobe_center_z/lower_lobe_length overlaps the base transition."
            )
        if lower_lobe_end_z >= tip_lobe_start_z:
            raise ValueError(
                "Vac-u-lock lower lobe overlaps the terminal lobe. Increase stem_length or reduce lobe lengths."
            )


@dataclass(frozen=True)
class ToyProfile:
    name: str
    description: str
    base_diameter: float
    straight_height: float
    bell_mid_radius: float
    bell_mid_height: float
    neck_diameter: float
    neck_height: float
    shaft_mid_radius: float
    shaft_mid_height: float
    shaft_diameter: float
    shaft_height: float
    total_height: float
    opening_diameter: float | None = None
    build_overrides: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, name: str, data: Mapping[str, Any]) -> "ToyProfile":
        payload = dict(data)
        payload.setdefault("description", "")
        payload.setdefault("build_overrides", {})
        payload["name"] = name
        return cls(**payload)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def validate(self) -> None:
        if self.base_diameter <= 0 or self.neck_diameter <= 0 or self.shaft_diameter <= 0:
            raise ValueError(f"Profile {self.name} has a non-positive diameter.")
        if self.opening_diameter is not None and self.opening_diameter <= 0:
            raise ValueError(f"Profile {self.name} opening_diameter must be positive when set.")
        if self.total_height <= self.shaft_height:
            raise ValueError(
                f"Profile {self.name} total_height must be above shaft_height."
            )
        if self.neck_height <= self.straight_height:
            raise ValueError(
                f"Profile {self.name} neck_height must be above straight_height."
            )

    @property
    def resolved_opening_diameter(self) -> float:
        if self.opening_diameter is not None:
            return self.opening_diameter
        return self.neck_diameter

    def build_lathe_profile(
        self,
        *,
        bottom_pad: float = 0.0,
        top_pad: float = 0.0,
    ) -> cq.Workplane:
        return (
            cq.Workplane("XZ")
            .moveTo(0.001, -bottom_pad)
            .lineTo(self.base_diameter / 2.0, -bottom_pad)
            .lineTo(self.base_diameter / 2.0, self.straight_height)
            .threePointArc(
                (self.bell_mid_radius, self.bell_mid_height),
                (self.neck_diameter / 2.0, self.neck_height),
            )
            .threePointArc(
                (self.shaft_mid_radius, self.shaft_mid_height),
                (self.shaft_diameter / 2.0, self.shaft_height),
            )
            .lineTo(self.shaft_diameter / 2.0, self.total_height + top_pad)
            .lineTo(0.001, self.total_height + top_pad)
            .close()
        )


BUILTIN_TOY_PROFILES = {
    "validation_mock": ToyProfile(
        name="validation_mock",
        description="Current validated mock profile carried over from cq_fillet3.py.",
        base_diameter=76.2,
        straight_height=8.89,
        bell_mid_radius=36.0,
        bell_mid_height=13.97,
        neck_diameter=44.45,
        neck_height=19.05,
        shaft_mid_radius=23.8,
        shaft_mid_height=24.05,
        shaft_diameter=48.26,
        shaft_height=29.05,
        total_height=60.0,
    )
}

# Keep a small non-zero core at the revolve axis so boolean unions do not
# collapse into degenerate seam edges in downstream meshers.
STEM_PROFILE_AXIS_EPSILON = 0.01
DOME_POLE_TRIM_Z = 0.01
STEM_PROFILE_SAMPLE_COUNT = 17

OLD_VAC_U_LOCK_PROFILE_PTS = (
    (0.001, 0),
    (8, 0),
    (8, 2),
    (7.5, 5),
    (6.5, 9),
    (6, 12),
    (6, 30),
    (6.2, 33),
    (7.0, 36),
    (8.5, 38),
    (9, 40),
    (8.5, 42),
    (7.0, 44),
    (6.2, 47),
    (6, 50),
    (6, 66),
    (6.2, 68),
    (7.0, 70),
    (7.5, 72),
    (7.5, 76),
    (6.5, 78),
    (4, 79.5),
    (0.001, 80),
)


def old_build_vac_u_lock_stem_shaft() -> cq.Workplane:
    return (
        cq.Workplane("XZ")
        .polyline(OLD_VAC_U_LOCK_PROFILE_PTS)
        .close()
        .revolve(360, (0, 0), (0, 1))
    )


def old_build_vac_u_lock_dome(config: BuildConfig) -> cq.Workplane:
    vac = config.vac_u_lock_adapter
    dome = cq.Workplane("XY").sphere(vac.dome_radius)
    keep_upper = (
        cq.Workplane("XY")
        .box(vac.dome_radius * 4, vac.dome_radius * 4, vac.dome_radius * 4)
        .translate((0, 0, vac.dome_radius * 2))
    )
    return dome.intersect(keep_upper)


def build_vac_u_lock_dome(config: BuildConfig) -> cq.Workplane:
    vac = config.vac_u_lock_adapter
    dome = old_build_vac_u_lock_dome(config)
    pole_trim = (
        cq.Workplane("XY")
        .box(vac.dome_radius * 6, vac.dome_radius * 6, vac.dome_radius * 2)
        .translate((0, 0, (vac.dome_radius * 2) - DOME_POLE_TRIM_Z))
    )
    return dome.cut(pole_trim)


def _build_radius_transition_points(
    *,
    start_radius: float,
    end_radius: float,
    start_z: float,
    end_z: float,
    sample_count: int = STEM_PROFILE_SAMPLE_COUNT,
) -> list[tuple[float, float]]:
    if math.isclose(start_z, end_z, abs_tol=1e-9):
        return [(end_radius, end_z)]

    points: list[tuple[float, float]] = []
    for index in range(sample_count):
        t_value = index / (sample_count - 1)
        blend = 0.5 * (1.0 - math.cos(math.pi * t_value))
        points.append(
            (
                start_radius + ((end_radius - start_radius) * blend),
                start_z + ((end_z - start_z) * t_value),
            )
        )
    return points


def _build_symmetric_lobe_points(
    *,
    shaft_radius: float,
    lobe_radius: float,
    center_z: float,
    length: float,
    sample_count: int = STEM_PROFILE_SAMPLE_COUNT,
) -> list[tuple[float, float]]:
    half_length = length / 2.0
    start_z = center_z - half_length
    points: list[tuple[float, float]] = []
    for index in range(sample_count):
        t_value = index / (sample_count - 1)
        lift = math.sin(math.pi * t_value) ** 2
        points.append(
            (
                shaft_radius + ((lobe_radius - shaft_radius) * lift),
                start_z + (length * t_value),
            )
        )
    return points


def _build_rounded_terminal_lobe_points(
    *,
    shaft_radius: float,
    lobe_radius: float,
    start_z: float,
    end_z: float,
    sample_count: int = STEM_PROFILE_SAMPLE_COUNT,
) -> list[tuple[float, float]]:
    peak_z = (start_z + end_z) / 2.0
    rise_count = (sample_count // 2) + 1
    cap_count = sample_count - rise_count + 1

    points: list[tuple[float, float]] = []
    for index in range(rise_count):
        t_value = index / (rise_count - 1)
        blend = 0.5 * (1.0 - math.cos(math.pi * t_value))
        points.append(
            (
                shaft_radius + ((lobe_radius - shaft_radius) * blend),
                start_z + ((peak_z - start_z) * t_value),
            )
        )
    for index in range(1, cap_count):
        theta = (math.pi / 2.0) * (index / (cap_count - 1))
        points.append(
            (
                lobe_radius * math.cos(theta),
                peak_z + ((end_z - peak_z) * math.sin(theta)),
            )
        )
    return points


def build_vac_u_lock_stem_profile_points(config: BuildConfig) -> list[tuple[float, float]]:
    vac = config.vac_u_lock_adapter
    shaft_radius = vac.shaft_diameter / 2.0
    base_radius = vac.base_diameter / 2.0
    lobe_radius = vac.lobe_diameter / 2.0
    lower_lobe_start_z = vac.lower_lobe_center_z - (vac.lower_lobe_length / 2.0)
    tip_lobe_start_z = vac.stem_length - vac.tip_lobe_length

    points: list[tuple[float, float]] = [
        (STEM_PROFILE_AXIS_EPSILON, 0.0),
        (base_radius, 0.0),
        (base_radius, vac.base_collar_height),
    ]
    base_transition_points = _build_radius_transition_points(
        start_radius=base_radius,
        end_radius=shaft_radius,
        start_z=vac.base_collar_height,
        end_z=vac.base_transition_height,
    )
    points.extend(base_transition_points[1:])
    points.append((shaft_radius, lower_lobe_start_z))
    lower_lobe_points = _build_symmetric_lobe_points(
        shaft_radius=shaft_radius,
        lobe_radius=lobe_radius,
        center_z=vac.lower_lobe_center_z,
        length=vac.lower_lobe_length,
    )
    points.extend(lower_lobe_points[1:])
    points.append((shaft_radius, tip_lobe_start_z))
    terminal_lobe_points = _build_rounded_terminal_lobe_points(
        shaft_radius=shaft_radius,
        lobe_radius=lobe_radius,
        start_z=tip_lobe_start_z,
        end_z=vac.stem_length,
    )
    points.extend(
        (max(STEM_PROFILE_AXIS_EPSILON, x_value), z_value)
        for x_value, z_value in terminal_lobe_points[1:]
    )
    return points


def build_vac_u_lock_stem_shaft(config: BuildConfig) -> cq.Workplane:
    return (
        cq.Workplane("XZ")
        .polyline(build_vac_u_lock_stem_profile_points(config))
        .close()
        .revolve(360, (0, 0), (0, 1))
    )


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "profile"


def format_mm_value(value: float) -> str:
    rounded = round(value, 1)
    if math.isclose(rounded, round(rounded), abs_tol=1e-9):
        return str(int(round(rounded)))
    return f"{rounded:.1f}".rstrip("0").rstrip(".")


def clincher_opening_text(profile: ToyProfile) -> str:
    return format_mm_value(profile.resolved_opening_diameter)


def clincher_opening_token(profile: ToyProfile) -> str:
    return f"{clincher_opening_text(profile).replace('.', 'p')}mm"


def export_part_file_stem(profile_name: str, part_name: str, profile: ToyProfile) -> str:
    if part_name == "clincher_bottom_cradle":
        return f"{profile_name}_clincher_bottom_{clincher_opening_token(profile)}"
    if part_name == "clincher_top_lock":
        return f"{profile_name}_clincher_top_{clincher_opening_token(profile)}"
    return f"{profile_name}_{part_name}"


def load_json_file(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def merge_nested_dicts(base: Mapping[str, Any], overrides: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overrides.items():
        current_value = merged.get(key)
        if isinstance(current_value, dict) and isinstance(value, Mapping):
            merged[key] = merge_nested_dicts(current_value, value)
            continue
        merged[key] = value
    return merged


def build_config_from_dict(data: Mapping[str, Any]) -> BuildConfig:
    normalized = dict(data)
    harness = dict(normalized.get("harness", {}))
    if "front_width" in harness and "bottom_width" not in harness:
        harness["bottom_width"] = harness.pop("front_width")
    if "rear_width" in harness and "top_width" not in harness:
        harness["top_width"] = harness.pop("rear_width")
    normalized["harness"] = harness

    return BuildConfig(
        harness=HarnessConfig(**dict(normalized.get("harness", {}))),
        harness_o_ring_boss=HarnessORingBossConfig(
            **dict(normalized.get("harness_o_ring_boss", {}))
        ),
        harness_label=HarnessLabelConfig(**dict(normalized.get("harness_label", {}))),
        adapter=AdapterConfig(**dict(normalized.get("adapter", {}))),
        clincher=ClincherConfig(**dict(normalized.get("clincher", {}))),
        vac_u_lock_adapter=VacULockAdapterConfig(
            **dict(normalized.get("vac_u_lock_adapter", {}))
        ),
        build=BuildSettings(**dict(normalized.get("build", {}))),
    )


def load_build_config(config_file: Path | None = None) -> BuildConfig:
    config = BuildConfig()
    candidate_paths: list[Path] = []
    if config_file is not None:
        candidate_paths.append(config_file)
    else:
        default_path = Path(__file__).with_name(CONFIG_FILE_NAME)
        if default_path.exists():
            candidate_paths.append(default_path)

    for path in candidate_paths:
        config_dict = merge_nested_dicts(asdict(config), load_json_file(path))
        config = build_config_from_dict(config_dict)

    config.validate()
    return config


def parse_profile_payload(payload: Mapping[str, Any]) -> dict[str, ToyProfile]:
    raw_profiles = payload.get("profiles", payload)
    profiles: dict[str, ToyProfile] = {}
    for name, profile_data in raw_profiles.items():
        profiles[name] = ToyProfile.from_dict(name, profile_data)
    return profiles


def load_profiles(profile_file: Path | None = None) -> dict[str, ToyProfile]:
    profiles = dict(BUILTIN_TOY_PROFILES)
    candidate_paths: list[Path] = []
    if profile_file is not None:
        candidate_paths.append(profile_file)
    else:
        default_path = Path(__file__).with_name(PROFILE_FILE_NAME)
        if default_path.exists():
            candidate_paths.append(default_path)

    for path in candidate_paths:
        profiles.update(parse_profile_payload(load_json_file(path)))

    for profile in profiles.values():
        profile.validate()

    return profiles


def resolve_build_config(base_config: BuildConfig, profile: ToyProfile) -> BuildConfig:
    if not profile.build_overrides:
        resolved_config = base_config
    else:
        merged = merge_nested_dicts(asdict(base_config), profile.build_overrides)
        resolved_config = build_config_from_dict(merged)

    resolved_top_z = resolved_config.clincher_top_z(profile)
    if not resolved_config.harness.floor_z < resolved_config.clincher.shoulder_z < resolved_top_z:
        raise ValueError("shoulder_z must sit between harness floor_z and the resolved clincher top.")
    return resolved_config


def resolve_clincher_style(config: BuildConfig, cli_style: str | None) -> str:
    style = cli_style or config.clincher.style
    if style not in CLINCHER_STYLES:
        raise ValueError(f"Unknown clincher style '{style}'.")
    return style


def apply_cli_config_overrides(
    config: BuildConfig,
    args: argparse.Namespace,
) -> BuildConfig:
    o_ring = config.harness_o_ring_boss
    updated_o_ring = o_ring
    if args.o_ring_boss_width is not None:
        updated_o_ring = replace(updated_o_ring, boss_width=args.o_ring_boss_width)
    if args.o_ring_boss_length is not None:
        updated_o_ring = replace(updated_o_ring, boss_length=args.o_ring_boss_length)
    if args.o_ring_boss_top_z_offset is not None:
        updated_o_ring = replace(
            updated_o_ring,
            top_z_offset=args.o_ring_boss_top_z_offset,
        )
    if args.o_ring_groove_depth is not None:
        updated_o_ring = replace(updated_o_ring, groove_depth=args.o_ring_groove_depth)

    vac = config.vac_u_lock_adapter
    updated_vac = vac
    if args.stem_pitch_deg is not None:
        updated_vac = replace(updated_vac, pitch_deg=args.stem_pitch_deg)

    if updated_o_ring is o_ring and updated_vac is vac:
        return config

    updated_config = replace(
        config,
        harness_o_ring_boss=updated_o_ring,
        vac_u_lock_adapter=updated_vac,
    )
    updated_config.validate()
    return updated_config


def build_harness_o_ring_boss(
    config: BuildConfig,
    side_sign: int,
) -> cq.Workplane | None:
    o_ring = config.harness_o_ring_boss
    if not o_ring.enabled:
        return None

    if side_sign not in (-1, 1):
        raise ValueError("side_sign must be -1 or 1.")

    def side_x(x_value: float) -> float:
        return side_sign * x_value

    start_y = config.harness_o_ring_boss_start_y
    end_y = config.harness_o_ring_boss_end_y
    top_z = config.harness_o_ring_boss_top_z
    inner_x_start = config.outer_x(start_y)
    inner_x_end = config.outer_x(end_y)
    root_blend_length = min(o_ring.fillet_radius, o_ring.boss_length / 2.5)
    if root_blend_length <= 0:
        right_boss = (
            cq.Workplane("XY")
            .polyline(
                [
                    (inner_x_start, start_y),
                    (inner_x_start + o_ring.boss_width, start_y),
                    (inner_x_end + o_ring.boss_width, end_y),
                    (inner_x_end, end_y),
                ]
            )
            .close()
            .extrude(top_z)
        )
    else:
        front_arc_start = (side_x(inner_x_start + root_blend_length), start_y)
        front_arc_end = (
            side_x(config.outer_x(start_y + root_blend_length)),
            start_y + root_blend_length,
        )
        front_arc_mid = (
            side_x(inner_x_start + (root_blend_length * 0.15)),
            start_y + (root_blend_length * 0.6),
        )
        rear_arc_start = (side_x(inner_x_end + root_blend_length), end_y)
        rear_arc_end = (
            side_x(config.outer_x(end_y - root_blend_length)),
            end_y - root_blend_length,
        )
        rear_arc_mid = (
            side_x(inner_x_end + (root_blend_length * 0.15)),
            end_y - (root_blend_length * 0.6),
        )
        right_boss = (
            cq.Workplane("XY")
            .moveTo(*front_arc_start)
            .lineTo(side_x(inner_x_start + o_ring.boss_width), start_y)
            .lineTo(side_x(inner_x_end + o_ring.boss_width), end_y)
            .lineTo(*rear_arc_start)
            .threePointArc(rear_arc_mid, rear_arc_end)
            .lineTo(*front_arc_end)
            .threePointArc(front_arc_mid, front_arc_start)
            .close()
            .extrude(top_z)
        )
    if o_ring.fillet_radius > 0:
        selector_pad = 0.25
        outer_face_selector = ">X" if side_sign > 0 else "<X"
        x_candidates = [
            side_x(inner_x_start + (o_ring.boss_width / 2.0)),
            side_x(inner_x_end + o_ring.boss_width + selector_pad),
        ]
        outer_box = cq.selectors.BoxSelector(
            (min(x_candidates), start_y - selector_pad, -selector_pad),
            (
                max(x_candidates),
                end_y + selector_pad,
                top_z + selector_pad,
            ),
        )
        right_boss = right_boss.faces(outer_face_selector).edges(outer_box).fillet(
            o_ring.fillet_radius
        )
    return right_boss


def build_harness_o_ring_boss_pair(config: BuildConfig) -> cq.Workplane | None:
    right_boss = build_harness_o_ring_boss(config, 1)
    left_boss = build_harness_o_ring_boss(config, -1)
    if right_boss is None or left_boss is None:
        return None
    return cq.Workplane(obj=cq.Compound.makeCompound([right_boss.val(), left_boss.val()]))


def build_harness_o_ring_groove(
    config: BuildConfig,
    side_sign: int,
) -> cq.Workplane | None:
    o_ring = config.harness_o_ring_boss
    if not o_ring.enabled:
        return None

    if side_sign not in (-1, 1):
        raise ValueError("side_sign must be -1 or 1.")

    def side_x(x_value: float) -> float:
        return side_sign * x_value

    start_y = config.harness_o_ring_boss_start_y
    end_y = config.harness_o_ring_boss_end_y

    def draw_groove_profile(
        workplane: cq.Workplane,
        y_value: float,
    ) -> cq.Workplane:
        groove_radius = o_ring.groove_diameter / 2.0
        groove_shoulder_z = o_ring.groove_depth - groove_radius
        right_side_x = config.outer_x(y_value)
        groove_center_x = side_x(right_side_x + o_ring.groove_center_offset_x)
        groove_left_x = side_x(right_side_x + o_ring.groove_center_offset_x - groove_radius)
        groove_right_x = side_x(right_side_x + o_ring.groove_center_offset_x + groove_radius)
        return (
            workplane.moveTo(groove_left_x, 0.0)
            .lineTo(groove_left_x, groove_shoulder_z)
            .threePointArc(
                (groove_center_x, o_ring.groove_depth),
                (groove_right_x, groove_shoulder_z),
            )
            .lineTo(groove_right_x, 0.0)
            .close()
        )

    right_groove = (
        draw_groove_profile(
            cq.Workplane("XZ").workplane(offset=-start_y),
            start_y,
        )
        .workplane(offset=-(end_y - start_y))
    )
    right_groove = (
        draw_groove_profile(right_groove, end_y)
        .loft(combine=True)
    )
    return right_groove


def build_harness_o_ring_groove_pair(config: BuildConfig) -> cq.Workplane | None:
    right_groove = build_harness_o_ring_groove(config, 1)
    left_groove = build_harness_o_ring_groove(config, -1)
    if right_groove is None or left_groove is None:
        return None
    return cq.Workplane(obj=cq.Compound.makeCompound([right_groove.val(), left_groove.val()]))


def apply_harness_top_fillet(
    plate: cq.Workplane,
    config: BuildConfig,
) -> cq.Workplane:
    radius = config.harness.top_fillet_radius
    if radius <= 0:
        return plate

    boss_start_y = config.harness.length - config.harness.boss_length
    tolerance = 1e-6
    top_edges = [
        edge
        for edge in plate.faces("+Z").edges().vals()
        if not (
            abs(edge.BoundingBox().ymin - boss_start_y) <= tolerance
            and abs(edge.BoundingBox().ymax - boss_start_y) <= tolerance
        )
    ]
    if not top_edges:
        return plate

    return cq.Workplane(obj=plate.findSolid().fillet(radius, top_edges))


def apply_harness_corner_fillet(
    plate: cq.Workplane,
    config: BuildConfig,
) -> cq.Workplane:
    radius = config.harness.corner_fillet_radius
    if radius <= 0:
        return plate

    harness = config.harness
    corner_points = (
        (-config.outer_x(0.0), 0.0),
        (config.outer_x(0.0), 0.0),
        (-config.outer_x(harness.length), harness.length),
        (config.outer_x(harness.length), harness.length),
    )
    tolerance = 1e-6
    corner_edges = []
    for edge in plate.edges("|Z").vals():
        box = edge.BoundingBox()
        edge_x = (box.xmin + box.xmax) / 2.0
        edge_y = (box.ymin + box.ymax) / 2.0
        if any(
            math.isclose(edge_x, corner_x, abs_tol=tolerance)
            and math.isclose(edge_y, corner_y, abs_tol=tolerance)
            for corner_x, corner_y in corner_points
        ):
            corner_edges.append(edge)

    if not corner_edges:
        return plate

    return cq.Workplane(obj=plate.findSolid().fillet(radius, corner_edges))


def build_rounded_slot_cutter(
    slot_width: float,
    slot_length: float,
    cut_height: float,
) -> cq.Workplane:
    if slot_width <= 0 or slot_length <= 0 or cut_height <= 0:
        raise ValueError("Rounded slot cutter dimensions must be positive.")
    if slot_length < slot_width:
        raise ValueError("Rounded slot length must be at least the slot width.")

    slot_radius = slot_width / 2.0
    straight_length = slot_length - slot_width

    if math.isclose(straight_length, 0.0, abs_tol=1e-9):
        return (
            cq.Workplane("XY")
            .workplane(offset=-(cut_height / 2.0))
            .circle(slot_radius)
            .extrude(cut_height)
        )

    slot_body = cq.Workplane("XY").box(slot_width, straight_length, cut_height)
    cap_offset_y = straight_length / 2.0
    front_cap = (
        cq.Workplane("XY")
        .workplane(offset=-(cut_height / 2.0))
        .circle(slot_radius)
        .extrude(cut_height)
        .translate((0.0, cap_offset_y, 0.0))
    )
    rear_cap = (
        cq.Workplane("XY")
        .workplane(offset=-(cut_height / 2.0))
        .circle(slot_radius)
        .extrude(cut_height)
        .translate((0.0, -cap_offset_y, 0.0))
    )
    return slot_body.union(front_cap).union(rear_cap)


def build_harness_plate(config: BuildConfig) -> cq.Workplane:
    harness = config.harness
    slot_cutter = build_rounded_slot_cutter(
        harness.slot_width,
        harness.slot_length,
        config.build.slot_cut_height,
    )

    pts_base = [
        (-config.outer_x(0), 0),
        (config.outer_x(0), 0),
        (config.outer_x(harness.length), harness.length),
        (-config.outer_x(harness.length), harness.length),
    ]
    plate = cq.Workplane("XY").polyline(pts_base).close().extrude(harness.wall_top_z)

    pts_boss = [
        (-config.outer_x(harness.length - harness.boss_length), harness.length - harness.boss_length),
        (config.outer_x(harness.length - harness.boss_length), harness.length - harness.boss_length),
        (config.outer_x(harness.length), harness.length),
        (-config.outer_x(harness.length), harness.length),
    ]
    boss_block = (
        cq.Workplane("XY")
        .workplane(offset=harness.wall_top_z)
        .polyline(pts_boss)
        .close()
        .extrude(harness.boss_top_z - harness.wall_top_z)
    )
    plate = plate.union(boss_block)
    plate = apply_harness_corner_fillet(plate, config)
    plate = apply_harness_top_fillet(plate, config)

    y_end = harness.length + config.build.track_overshoot_y
    pts_floor = [
        (-config.track_floor_x(harness.track_start_y), harness.track_start_y),
        (config.track_floor_x(harness.track_start_y), harness.track_start_y),
        (config.track_floor_x(y_end), y_end),
        (-config.track_floor_x(y_end), y_end),
    ]
    pts_roof = [
        (-config.track_roof_x(harness.track_start_y), harness.track_start_y),
        (config.track_roof_x(harness.track_start_y), harness.track_start_y),
        (config.track_roof_x(y_end), y_end),
        (-config.track_roof_x(y_end), y_end),
    ]

    track_cutter = (
        cq.Workplane("XY")
        .workplane(offset=harness.floor_z)
        .polyline(pts_floor)
        .close()
        .workplane(offset=config.track_vertical)
        .polyline(pts_roof)
        .close()
        .loft(combine=True)
    )
    track_clearance = (
        cq.Workplane("XY")
        .workplane(offset=harness.wall_top_z - config.build.track_clearance_epsilon)
        .polyline(pts_roof)
        .close()
        .extrude(config.build.track_clearance_height)
    )
    plate = plate.cut(track_cutter).cut(track_clearance)

    for y_slot in (config.lower_slot_center_y, config.upper_slot_center_y):
        slot_center_x = (
            config.outer_x(y_slot)
            - harness.slot_outer_offset
            - (harness.slot_width / 2.0)
        )
        slot_left = (
            slot_cutter
            .rotate((0, 0, 0), (0, 0, 1), config.wall_angle_deg)
            .translate((-slot_center_x, y_slot, harness.floor_z))
        )
        slot_right = (
            slot_cutter
            .rotate((0, 0, 0), (0, 0, 1), -config.wall_angle_deg)
            .translate((slot_center_x, y_slot, harness.floor_z))
        )
        plate = plate.cut(slot_left).cut(slot_right)

    pin_hole = (
        cq.Workplane("YZ")
        .center(config.pin_hole_y, harness.pin_hole_z)
        .cylinder(config.build.pin_hole_cut_length, harness.pin_hole_diameter / 2.0)
    )
    plate = plate.cut(pin_hole)

    o_ring_boss_pair = build_harness_o_ring_boss_pair(config)
    if o_ring_boss_pair is None:
        return plate

    o_ring_groove_pair = build_harness_o_ring_groove_pair(config)
    plate = plate.union(o_ring_boss_pair)
    if o_ring_groove_pair is not None:
        plate = plate.cut(o_ring_groove_pair)

    return plate


def build_mock_toy(profile: ToyProfile, config: BuildConfig) -> cq.Workplane:
    return (
        profile.build_lathe_profile()
        .revolve(360, (0, 0), (0, 1))
        .translate((0, config.toy_center_y, config.harness.floor_z))
    )


def build_mock_toy_cutter(profile: ToyProfile, config: BuildConfig) -> cq.Workplane:
    return (
        profile.build_lathe_profile(
            bottom_pad=config.build.toy_cutter_bottom_pad,
            top_pad=config.build.toy_cutter_top_pad,
        )
        .revolve(360, (0, 0), (0, 1))
        .translate((0, config.toy_center_y, config.harness.floor_z))
    )


def build_adapter_base(
    config: BuildConfig,
    *,
    side_clearance: float | None = None,
    pin_gap: float | None = None,
    roof_z: float | None = None,
) -> cq.Workplane:
    gap = config.adapter.side_clearance if side_clearance is None else side_clearance
    end_y = config.adapter_end_y if pin_gap is None else config.adapter_end_y_for_pin_gap(pin_gap)
    resolved_roof_z = config.track_vertical if roof_z is None else roof_z

    pts_floor = [
        (-(config.track_floor_x(config.adapter_start_y) - gap), config.adapter_start_y),
        ((config.track_floor_x(config.adapter_start_y) - gap), config.adapter_start_y),
        ((config.track_floor_x(end_y) - gap), end_y),
        (-(config.track_floor_x(end_y) - gap), end_y),
    ]
    pts_roof = [
        (-(config.track_roof_x(config.adapter_start_y) - gap), config.adapter_start_y),
        ((config.track_roof_x(config.adapter_start_y) - gap), config.adapter_start_y),
        ((config.track_roof_x(end_y) - gap), end_y),
        (-(config.track_roof_x(end_y) - gap), end_y),
    ]

    return (
        cq.Workplane("XY")
        .polyline(pts_floor)
        .close()
        .workplane(offset=resolved_roof_z)
        .polyline(pts_roof)
        .close()
        .loft(combine=True)
    )


def _build_vac_u_lock_adapter_with_stem(
    config: BuildConfig,
    stem_shaft: cq.Workplane,
    dome: cq.Workplane,
) -> cq.Workplane:
    vac = config.vac_u_lock_adapter
    adapter_base = build_adapter_base(
        config,
        side_clearance=vac.side_clearance,
        pin_gap=vac.pin_gap,
        roof_z=config.vac_u_lock_adapter_roof_z,
    )

    dome_y_pos = config.adapter_start_y + (
        (config.vac_u_lock_adapter_end_y - config.adapter_start_y) * vac.dome_y_pct
    )
    stem_pitched = (
        stem_shaft.translate((0, 0, vac.dome_radius - vac.embed_depth))
        .rotate((0, 0, 0), (1, 0, 0), vac.pitch_deg)
    )

    adapter = (
        adapter_base
        .union(dome.translate((0, dome_y_pos, config.vac_u_lock_weld_z)))
        .union(stem_pitched.translate((0, dome_y_pos, config.vac_u_lock_weld_z)))
    )
    return cq.Workplane(obj=adapter.solids().val())


def old_build_vac_u_lock_adapter(config: BuildConfig) -> cq.Workplane:
    return _build_vac_u_lock_adapter_with_stem(
        config,
        old_build_vac_u_lock_stem_shaft(),
        old_build_vac_u_lock_dome(config),
    )


def build_vac_u_lock_adapter(config: BuildConfig) -> cq.Workplane:
    return _build_vac_u_lock_adapter_with_stem(
        config,
        build_vac_u_lock_stem_shaft(config),
        build_vac_u_lock_dome(config),
    )


def get_clincher_base_points(config: BuildConfig) -> list[tuple[float, float]]:
    gap = config.adapter.side_clearance
    return [
        (-(config.track_roof_x(config.adapter_start_y) - gap), config.adapter_start_y),
        ((config.track_roof_x(config.adapter_start_y) - gap), config.adapter_start_y),
        ((config.track_roof_x(config.adapter_end_y) - gap), config.adapter_end_y),
        (-(config.track_roof_x(config.adapter_end_y) - gap), config.adapter_end_y),
    ]


def finalize_clincher_body(
    *,
    clincher_body: cq.Workplane,
    config: BuildConfig,
    toy_cutter: cq.Workplane,
    fillet_radius: float,
) -> cq.Workplane:
    if fillet_radius > 0:
        clincher_body = clincher_body.edges(">Z").fillet(fillet_radius)
    clincher_body = clincher_body.cut(toy_cutter)
    return build_adapter_base(config).union(clincher_body)


def old_build_full_clincher(
    profile: ToyProfile,
    config: BuildConfig,
    toy_cutter: cq.Workplane,
) -> cq.Workplane:
    clincher = config.clincher
    top_z = config.clincher_top_z(profile)
    pts_clincher_top = [
        (-clincher.legacy_top_half_width, config.adapter_start_y),
        (clincher.legacy_top_half_width, config.adapter_start_y),
        (clincher.legacy_top_half_width, config.adapter_end_y),
        (-clincher.legacy_top_half_width, config.adapter_end_y),
    ]

    clincher_body = (
        cq.Workplane("XY")
        .workplane(offset=config.harness.floor_z)
        .polyline(get_clincher_base_points(config))
        .close()
        .workplane(offset=top_z - config.harness.floor_z)
        .polyline(pts_clincher_top)
        .close()
        .loft(combine=True)
    )
    return finalize_clincher_body(
        clincher_body=clincher_body,
        config=config,
        toy_cutter=toy_cutter,
        fillet_radius=clincher.legacy_top_fillet_radius,
    )


def build_organic_buttress_full_clincher(
    profile: ToyProfile,
    config: BuildConfig,
    toy_cutter: cq.Workplane,
) -> cq.Workplane:
    clincher = config.clincher
    top_z = config.clincher_top_z(profile)

    clincher_body = (
        cq.Workplane("XY")
        .workplane(offset=config.harness.floor_z)
        .polyline(get_clincher_base_points(config))
        .close()
        .workplane(offset=clincher.shoulder_z - config.harness.floor_z)
        .center(0, config.toy_center_y)
        .ellipse(clincher.shoulder_half_width, clincher.shoulder_half_length)
        .workplane(offset=top_z - clincher.shoulder_z)
        .center(0, 0)
        .ellipse(clincher.top_half_width, clincher.top_half_length)
        .loft(combine=True)
    )
    return finalize_clincher_body(
        clincher_body=clincher_body,
        config=config,
        toy_cutter=toy_cutter,
        fillet_radius=clincher.top_fillet_radius,
    )


def build_full_clincher(
    profile: ToyProfile,
    config: BuildConfig,
    toy_cutter: cq.Workplane,
    clincher_style: str | None = None,
) -> cq.Workplane:
    style = resolve_clincher_style(config, clincher_style)
    if style == "legacy_rectangular":
        return old_build_full_clincher(profile, config, toy_cutter)
    if style == "organic_buttress":
        return build_organic_buttress_full_clincher(profile, config, toy_cutter)
    raise ValueError(f"Unhandled clincher style '{style}'.")


def split_clincher(
    full_clincher: cq.Workplane,
    config: BuildConfig,
) -> tuple[cq.Workplane, cq.Workplane]:
    split_plane = cq.Workplane("XZ").workplane(offset=config.split_y).add(full_clincher.val())
    bottom = split_plane.split(keepTop=True)
    top = split_plane.split(keepBottom=True)
    return bottom, top


def select_clincher_size_label_top_face(
    part: cq.Workplane,
    config: BuildConfig,
) -> tuple[cq.Vector, cq.BoundBox] | None:
    candidates: list[tuple[float, float, cq.Vector, cq.BoundBox]] = []
    for face in part.faces().vals():
        box = face.BoundingBox()
        if abs(box.zmax - box.zmin) >= 1e-6:
            continue
        if box.xmax <= 0 or box.xmin >= 0:
            continue

        center = face.Center()
        try:
            normal = face.normalAt(center)
        except Exception:
            continue

        if normal.z <= 0.9:
            continue
        if not math.isclose(center.z, config.harness.floor_z, abs_tol=1e-6):
            continue

        candidates.append((-face.Area(), abs(center.x), center, box))

    if not candidates:
        return None

    _, _, center, box = min(candidates, key=lambda item: (item[0], item[1]))
    return center, box


def select_harness_label_floor_face(
    part: cq.Workplane,
    config: BuildConfig,
) -> tuple[cq.Vector, cq.BoundBox] | None:
    candidates: list[tuple[float, float, cq.Vector, cq.BoundBox]] = []
    tolerance = 1e-6
    for face in part.faces().vals():
        box = face.BoundingBox()
        if abs(box.zmax - box.zmin) >= tolerance:
            continue
        if box.xmax <= 0 or box.xmin >= 0:
            continue
        if box.ymin < (config.harness.track_start_y - tolerance):
            continue

        center = face.Center()
        try:
            normal = face.normalAt(center)
        except Exception:
            continue

        if normal.z <= 0.9:
            continue
        if not math.isclose(center.z, config.harness.floor_z, abs_tol=tolerance):
            continue

        candidates.append((-face.Area(), abs(center.x), center, box))

    if not candidates:
        return None

    _, _, center, box = min(candidates, key=lambda item: (item[0], item[1]))
    return center, box


def nontrivial_solids(
    workplane: cq.Workplane,
    *,
    min_volume: float = TEXT_INSERT_MIN_SOLID_VOLUME_MM3,
) -> list[cq.Shape]:
    return [solid for solid in workplane.solids().vals() if solid.Volume() > min_volume]


def build_horizontal_text_insert_solid(
    *,
    lines: Sequence[str],
    center_x: float,
    center_y: float,
    target_z: float,
    font_size: float,
    depth: float,
    line_spacing: float,
) -> cq.Workplane:
    resolved_lines = [line.strip() for line in lines if line.strip()]
    if not resolved_lines:
        raise ValueError("Text insert requires at least one non-empty line.")

    text_plane = cq.Plane(
        origin=(center_x, center_y, target_z),
        xDir=(1.0, 0.0, 0.0),
        normal=(0.0, 0.0, 1.0),
    )
    text_solid: cq.Workplane | None = None
    total_height = (len(resolved_lines) - 1) * line_spacing
    for index, line in enumerate(resolved_lines):
        y_offset = (total_height / 2.0) - (index * line_spacing)
        line_solid = (
            cq.Workplane(text_plane)
            .center(0.0, y_offset)
            .text(
                line,
                font_size,
                depth,
                combine=False,
                font=TEXT_INSERT_FONT,
                kind="bold",
                halign="center",
                valign="center",
            )
            .translate((0.0, 0.0, -depth))
        )
        text_solid = line_solid if text_solid is None else text_solid.union(line_solid)

    assert text_solid is not None
    text_box = text_solid.val().BoundingBox()
    backer_face_inset = min(TEXT_INSERT_BACKER_FACE_INSET_MM, depth * 0.3)
    backer_thickness = max(depth - backer_face_inset, depth * 0.6)
    backer = (
        cq.Workplane("XY")
        .box(
            (text_box.xmax - text_box.xmin) + TEXT_INSERT_BACKER_MARGIN_MM,
            (text_box.ymax - text_box.ymin) + TEXT_INSERT_BACKER_MARGIN_MM,
            backer_thickness,
        )
        .translate(
            (
                (text_box.xmin + text_box.xmax) / 2.0,
                (text_box.ymin + text_box.ymax) / 2.0,
                target_z - backer_face_inset - (backer_thickness / 2.0),
            )
        )
    )
    return text_solid.union(backer)


def build_text_glyph_solids(
    *,
    text: str,
    center_x: float,
    center_y: float,
    target_z: float,
    font_size: float,
    depth: float,
    font: str = TEXT_INSERT_FONT,
    font_kind: str = "bold",
) -> cq.Workplane:
    base_plane = cq.Plane(
        origin=(center_x, center_y, target_z - depth),
        xDir=(1.0, 0.0, 0.0),
        normal=(0.0, 0.0, 1.0),
    )
    flat_text = cq.Compound.makeText(
        text,
        font_size,
        0.0,
        font=font,
        kind=font_kind,
        halign="center",
        valign="center",
        position=base_plane,
    )
    glyph_faces = sorted(
        flat_text.Faces(),
        key=lambda face: (face.BoundingBox().xmin, face.BoundingBox().ymin),
    )
    glyph_solids = [
        cq.Workplane(obj=cq.Solid.extrudeLinear(face, cq.Vector(0.0, 0.0, depth)))
        for face in glyph_faces
    ]
    if not glyph_solids:
        raise ValueError("Text glyph solid generation produced no geometry.")
    return glyph_solids


def build_hidden_label_bar(
    *,
    center_x: float,
    center_y: float,
    width: float,
    height: float,
    target_z: float,
    hidden_depth: float,
    surface_cap: float,
) -> cq.Workplane:
    if width <= 0 or height <= 0:
        raise ValueError("Hidden label bars require positive XY dimensions.")
    if hidden_depth <= 0:
        raise ValueError("Hidden label bar depth must remain positive.")
    return (
        cq.Workplane("XY")
        .box(width, height, hidden_depth)
        .translate(
            (
                center_x,
                center_y,
                target_z - surface_cap - (hidden_depth / 2.0),
            )
        )
    )


def line_gap_intervals(
    glyph_boxes: Sequence[cq.BoundBox],
) -> list[tuple[float, float]]:
    return [
        (left.xmax, right.xmin)
        for left, right in zip(glyph_boxes, glyph_boxes[1:])
        if (right.xmin - left.xmax) > 1e-6
    ]


def widest_interval_intersection(
    intervals_a: Sequence[tuple[float, float]],
    intervals_b: Sequence[tuple[float, float]],
) -> tuple[float, float] | None:
    intersections = []
    for a_min, a_max in intervals_a:
        for b_min, b_max in intervals_b:
            overlap_min = max(a_min, b_min)
            overlap_max = min(a_max, b_max)
            if (overlap_max - overlap_min) > 1e-6:
                intersections.append((overlap_min, overlap_max))
    if not intersections:
        return None
    return max(intersections, key=lambda interval: interval[1] - interval[0])


def glyph_bridge_anchor_interval(
    glyph_solid: cq.Workplane,
    *,
    bridge_center_y: float,
    bridge_height: float,
    target_z: float,
    hidden_depth: float,
    surface_cap: float,
) -> tuple[float, float] | None:
    glyph_box = glyph_solid.val().BoundingBox()
    probe = build_hidden_label_bar(
        center_x=(glyph_box.xmin + glyph_box.xmax) / 2.0,
        center_y=bridge_center_y,
        width=(glyph_box.xmax - glyph_box.xmin) + 0.2,
        height=bridge_height,
        target_z=target_z,
        hidden_depth=hidden_depth,
        surface_cap=surface_cap,
    )
    contact = glyph_solid.intersect(probe)
    contact_solids = contact.solids().vals()
    if not contact_solids:
        return None
    contact_boxes = [solid.BoundingBox() for solid in contact_solids]
    return (
        min(box.xmin for box in contact_boxes),
        max(box.xmax for box in contact_boxes),
    )


def build_clincher_size_label_solid(
    part: cq.Workplane,
    profile: ToyProfile,
    config: BuildConfig,
) -> cq.Workplane | None:
    face_contact_depth = min(
        CLINCHER_LABEL_DEPTH_MM,
        max(0.35, (config.harness.floor_z * 0.45)),
    )
    label_face = select_clincher_size_label_top_face(part, config)
    if label_face is None:
        return None

    label_face_center, label_face_box = label_face
    target_z = label_face_box.zmax
    face_height = label_face_box.ymax - label_face_box.ymin
    away_from_split_direction = -1.0 if label_face_center.y < config.split_y else 1.0
    label_center_y = label_face_center.y + (
        away_from_split_direction * face_height * CLINCHER_LABEL_TOP_FACE_Y_OFFSET_RATIO
    )
    font_size = min(
        face_height * CLINCHER_LABEL_TOP_FACE_HEIGHT_SCALE,
        (label_face_box.xmax - label_face_box.xmin) * CLINCHER_LABEL_TOP_FACE_WIDTH_SCALE,
    )
    return build_horizontal_text_insert_solid(
        lines=(clincher_opening_text(profile),),
        center_x=label_face_center.x,
        center_y=label_center_y,
        target_z=target_z,
        font_size=font_size,
        depth=face_contact_depth,
        line_spacing=font_size,
    )


def build_harness_label_solid(
    part: cq.Workplane,
    config: BuildConfig,
) -> cq.Workplane | None:
    label = config.harness_label
    if not label.enabled:
        return None

    label_lines = [label.line1, label.line2]
    if not any(line.strip() for line in label_lines):
        return None

    label_face = select_harness_label_floor_face(part, config)
    if label_face is None:
        return None

    _, label_face_box = label_face
    groove_height = label_face_box.ymax - label_face_box.ymin
    label_center_y = label_face_box.ymin + (groove_height * HARNESS_LABEL_CENTER_Y_RATIO)
    line_spacing = label.font_size * HARNESS_LABEL_LINE_SPACING_RATIO
    resolved_lines = [line.strip() for line in label_lines if line.strip()]
    total_height = (len(resolved_lines) - 1) * line_spacing
    target_z = label_face_box.zmax
    hidden_depth = min(HARNESS_LABEL_HIDDEN_BRIDGE_DEPTH_MM, label.depth * 0.30)
    surface_cap = label.depth - hidden_depth
    if surface_cap <= 0 or surface_cap >= label.depth:
        raise ValueError("Harness label hidden cap must stay between zero and the label depth.")
    if hidden_depth <= 0:
        raise ValueError("Harness label hidden connector depth must remain positive.")

    line_bridge_heights: list[float] = []
    line_bridge_y_values: list[float] = []
    line_gap_sets: list[list[tuple[float, float]]] = []
    label_solid: cq.Workplane | None = None
    for index, line in enumerate(resolved_lines):
        y_offset = (total_height / 2.0) - (index * line_spacing)
        line_center_y = label_center_y + y_offset
        glyph_solids = build_text_glyph_solids(
            text=line,
            center_x=0.0,
            center_y=line_center_y,
            target_z=target_z,
            font_size=label.font_size,
            depth=label.depth,
            font=HARNESS_LABEL_FONT,
            font_kind=HARNESS_LABEL_FONT_KIND,
        )
        glyph_boxes = [glyph_solid.val().BoundingBox() for glyph_solid in glyph_solids]
        line_ymin = min(box.ymin for box in glyph_boxes)
        line_ymax = max(box.ymax for box in glyph_boxes)
        bridge_height = min(
            HARNESS_LABEL_GLYPH_BRIDGE_HEIGHT_MM,
            max(0.35, (line_ymax - line_ymin) * 0.08),
        )
        line_bridge_heights.append(bridge_height)
        bridge_center_y = line_ymin + HARNESS_LABEL_GLYPH_BRIDGE_BOTTOM_INSET_MM + (
            bridge_height / 2.0
        )
        line_bridge_y_values.append(bridge_center_y)
        line_gap_sets.append(line_gap_intervals(glyph_boxes))

        line_insert: cq.Workplane | None = None
        for glyph_solid in glyph_solids:
            line_insert = glyph_solid if line_insert is None else line_insert.union(glyph_solid)
        assert line_insert is not None

        for left_glyph, right_glyph in zip(glyph_solids, glyph_solids[1:]):
            pair_bridge_center_y = bridge_center_y
            left_interval = glyph_bridge_anchor_interval(
                left_glyph,
                bridge_center_y=pair_bridge_center_y,
                bridge_height=bridge_height,
                target_z=target_z,
                hidden_depth=hidden_depth,
                surface_cap=surface_cap,
            )
            right_interval = glyph_bridge_anchor_interval(
                right_glyph,
                bridge_center_y=pair_bridge_center_y,
                bridge_height=bridge_height,
                target_z=target_z,
                hidden_depth=hidden_depth,
                surface_cap=surface_cap,
            )
            if left_interval is None or right_interval is None:
                left_box = left_glyph.val().BoundingBox()
                right_box = right_glyph.val().BoundingBox()
                pair_bridge_center_y = (
                    max(left_box.ymin, right_box.ymin)
                    + HARNESS_LABEL_GLYPH_BRIDGE_BOTTOM_INSET_MM
                    + (bridge_height / 2.0)
                )
                left_interval = glyph_bridge_anchor_interval(
                    left_glyph,
                    bridge_center_y=pair_bridge_center_y,
                    bridge_height=bridge_height,
                    target_z=target_z,
                    hidden_depth=hidden_depth,
                    surface_cap=surface_cap,
                )
                right_interval = glyph_bridge_anchor_interval(
                    right_glyph,
                    bridge_center_y=pair_bridge_center_y,
                    bridge_height=bridge_height,
                    target_z=target_z,
                    hidden_depth=hidden_depth,
                    surface_cap=surface_cap,
                )
                if left_interval is None or right_interval is None:
                    continue
            left_anchor_x = left_interval[1]
            right_anchor_x = right_interval[0]
            bridge = build_hidden_label_bar(
                center_x=(left_anchor_x + right_anchor_x) / 2.0,
                center_y=pair_bridge_center_y,
                width=max(
                    HARNESS_LABEL_GLYPH_BRIDGE_WIDTH_MM,
                    (right_anchor_x - left_anchor_x)
                    + (2.0 * HARNESS_LABEL_GLYPH_BRIDGE_OVERLAP_MM),
                ),
                height=bridge_height,
                target_z=target_z,
                hidden_depth=hidden_depth,
                surface_cap=surface_cap,
            )
            line_insert = line_insert.union(bridge)
        label_solid = line_insert if label_solid is None else label_solid.union(line_insert)

    if label_solid is None or not line_gap_sets:
        return None

    if len(line_gap_sets) > 1:
        shared_gap = widest_interval_intersection(line_gap_sets[0], line_gap_sets[1])
        interline_center_x = 0.0
        interline_width = HARNESS_LABEL_INTERLINE_BRIDGE_WIDTH_MM
        if shared_gap is not None:
            interline_center_x = (shared_gap[0] + shared_gap[1]) / 2.0
            interline_width = min(
                HARNESS_LABEL_INTERLINE_BRIDGE_WIDTH_MM,
                shared_gap[1] - shared_gap[0],
            )
        label_solid = label_solid.union(
            build_hidden_label_bar(
                center_x=interline_center_x,
                center_y=(line_bridge_y_values[0] + line_bridge_y_values[1]) / 2.0,
                width=interline_width,
                height=(
                    abs(line_bridge_y_values[0] - line_bridge_y_values[1])
                    + max(line_bridge_heights)
                ),
                target_z=target_z,
                hidden_depth=hidden_depth,
                surface_cap=surface_cap,
            )
        )

    label_box = label_solid.val().BoundingBox()
    y_shift = 0.0
    min_y = label_face_box.ymin + HARNESS_LABEL_BOUNDARY_MARGIN_MM
    max_y = label_face_box.ymax - HARNESS_LABEL_BOUNDARY_MARGIN_MM
    if label_box.ymin < min_y:
        y_shift += min_y - label_box.ymin
    if label_box.ymax > max_y:
        y_shift -= label_box.ymax - max_y
    if not math.isclose(y_shift, 0.0, abs_tol=1e-6):
        label_solid = label_solid.translate((0.0, y_shift, 0.0))
        label_box = label_solid.val().BoundingBox()

    sample_y_values = (
        label_box.ymin,
        (label_box.ymin + label_box.ymax) / 2.0,
        label_box.ymax,
    )
    # The label sits on the groove floor, so it can safely use the full floor
    # width even when the dovetail roof above it is narrower.
    available_half_width = min(config.track_floor_x(y_value) for y_value in sample_y_values)
    label_half_width = max(abs(label_box.xmin), abs(label_box.xmax))
    if label_half_width >= (available_half_width - HARNESS_LABEL_BOUNDARY_MARGIN_MM):
        raise ValueError(
            "Harness label text is too wide for the dovetail groove floor. "
            "Reduce harness_label.font_size or shorten the label text."
        )

    return label_solid


def build_part_with_text_insert(
    part: cq.Workplane,
    label_solid: cq.Workplane | None,
    *,
    feature_name: str,
) -> cq.Workplane:
    if label_solid is None:
        return part

    base = part.cut(label_solid)
    insert = label_solid.intersect(part)
    base_solids = sorted(
        nontrivial_solids(base),
        key=lambda solid: solid.Volume(),
        reverse=True,
    )
    if not base_solids:
        raise ValueError(f"{feature_name} cut removed the entire base body.")
    insert_solids = sorted(
        nontrivial_solids(insert),
        key=lambda solid: solid.Volume(),
        reverse=True,
    )
    if not insert_solids:
        raise ValueError(f"{feature_name} did not produce an insert body inside the part.")

    cleaned_base = cq.Workplane(obj=base_solids[0])
    cleaned_insert = cq.Workplane(obj=insert_solids[0])
    residual_insert_fragments: list[cq.Shape] = []
    for fragment in insert_solids[1:]:
        candidate_insert = cleaned_insert.union(cq.Workplane(obj=fragment))
        if len(nontrivial_solids(candidate_insert)) == 1:
            cleaned_insert = candidate_insert
            continue
        residual_insert_fragments.append(fragment)

    if residual_insert_fragments:
        raise ValueError(f"{feature_name} produced detached insert fragments that could not be merged.")

    residual_fragments: list[cq.Shape] = []
    for fragment in base_solids[1:]:
        candidate_insert = cleaned_insert.union(cq.Workplane(obj=fragment))
        if len(nontrivial_solids(candidate_insert)) == 1:
            cleaned_insert = candidate_insert
            continue
        residual_fragments.append(fragment)

    if residual_fragments:
        raise ValueError(
            f"{feature_name} left detached base fragments that could not be merged into the insert body."
        )

    if len(nontrivial_solids(cleaned_base)) != 1 or len(nontrivial_solids(cleaned_insert)) != 1:
        raise ValueError(f"{feature_name} export must resolve to exactly two solids.")

    return cq.Workplane(obj=cq.Compound.makeCompound([cleaned_base.val(), cleaned_insert.val()]))


def build_clincher_with_size_insert(
    part: cq.Workplane,
    profile: ToyProfile,
    config: BuildConfig,
) -> cq.Workplane:
    return build_part_with_text_insert(
        part,
        build_clincher_size_label_solid(part, profile, config),
        feature_name="Clincher size label",
    )


def build_harness_plate_with_label(
    plate: cq.Workplane,
    config: BuildConfig,
) -> cq.Workplane:
    return build_part_with_text_insert(
        plate,
        build_harness_label_solid(plate, config),
        feature_name="Harness groove label",
    )


def build_parts(
    profile: ToyProfile,
    config: BuildConfig,
    clincher_style: str | None = None,
) -> dict[str, cq.Workplane]:
    harness_plate = build_harness_plate_with_label(build_harness_plate(config), config)
    vac_u_lock_adapter = build_vac_u_lock_adapter(config)
    mock_toy = build_mock_toy(profile, config)
    toy_cutter = build_mock_toy_cutter(profile, config)
    full_clincher = build_full_clincher(profile, config, toy_cutter, clincher_style)
    clincher_bottom_cradle, clincher_top_lock = split_clincher(full_clincher, config)
    clincher_bottom_cradle = build_clincher_with_size_insert(
        clincher_bottom_cradle,
        profile,
        config,
    )
    clincher_top_lock = build_clincher_with_size_insert(
        clincher_top_lock,
        profile,
        config,
    )

    return {
        "harness_plate": harness_plate,
        "vac_u_lock_adapter": vac_u_lock_adapter,
        "clincher_bottom_cradle": clincher_bottom_cradle,
        "clincher_top_lock": clincher_top_lock,
        "mock_toy": mock_toy,
    }


def build_style_comparison_parts(
    profile: ToyProfile,
    config: BuildConfig,
) -> dict[str, cq.Workplane]:
    toy_cutter = build_mock_toy_cutter(profile, config)
    return {
        f"{style}_full_clincher": build_full_clincher(profile, config, toy_cutter, style)
        for style in CLINCHER_STYLES
    }


def resolve_parts(
    parts: Mapping[str, cq.Workplane],
    selected_parts: Sequence[str],
) -> dict[str, cq.Workplane]:
    if not selected_parts or "all" in selected_parts:
        return {name: parts[name] for name in PART_EXPORT_ORDER}

    normalized_selected = {PART_NAME_ALIASES.get(name, name) for name in selected_parts}
    resolved = {}
    for name in PART_EXPORT_ORDER:
        if name in normalized_selected:
            resolved[name] = parts[name]
    return resolved


def export_parts(
    parts: Mapping[str, cq.Workplane],
    *,
    output_dir: Path,
    profile_name: str,
    profile: ToyProfile,
    formats: Sequence[str],
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    output_paths: list[Path] = []

    for part_name, part in parts.items():
        for fmt in formats:
            output_path = output_dir / f"{export_part_file_stem(profile_name, part_name, profile)}.{fmt}"
            exporters.export(part, str(output_path), exportType=fmt.upper())
            output_paths.append(output_path)

    return output_paths


def layout_preview_compound(
    parts: Mapping[str, cq.Workplane],
    *,
    gap: float,
) -> cq.Compound:
    shapes: list[cq.Shape] = []
    x_cursor = 0.0

    for part in parts.values():
        shape = part.val()
        bbox = shape.BoundingBox()
        dx = x_cursor - bbox.xmin
        dy = -((bbox.ymin + bbox.ymax) / 2.0)
        dz = -bbox.zmin
        shapes.append(shape.translate((dx, dy, dz)))
        x_cursor += (bbox.xmax - bbox.xmin) + gap

    return cq.Compound.makeCompound(shapes)


def export_preview_svg(
    parts: Mapping[str, cq.Workplane],
    *,
    output_path: Path,
    gap: float,
) -> Path:
    compound = layout_preview_compound(parts, gap=gap)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(exporters.getSVG(compound), encoding="utf-8")
    return output_path


def export_vac_u_lock_stem_profile_svg(
    config: BuildConfig,
    *,
    output_path: Path,
) -> Path:
    vac = config.vac_u_lock_adapter
    right_profile = build_vac_u_lock_stem_profile_points(config)[1:-1]
    mirrored_profile = [(-x_value, z_value) for x_value, z_value in reversed(right_profile)]
    outline_points = [(0.0, 0.0), *right_profile, (0.0, vac.stem_length), *mirrored_profile]

    max_radius = max(x_value for x_value, _ in right_profile)
    lower_lobe_radius = vac.lobe_diameter / 2.0
    tip_lobe_peak_z = vac.stem_length - (vac.tip_lobe_length / 2.0)
    scale = 6.0
    side_margin = 90.0
    top_margin = 40.0
    bottom_margin = 140.0
    width = int(((max_radius * 2.0) * scale) + (side_margin * 2.0))
    height = int((vac.stem_length * scale) + top_margin + bottom_margin)
    origin_x = width / 2.0
    origin_y = height - bottom_margin

    def svg_point(x_value: float, z_value: float) -> tuple[float, float]:
        return (
            origin_x + (x_value * scale),
            origin_y - (z_value * scale),
        )

    def fmt(value: float) -> str:
        return f"{value:.1f}"

    def path_d(points: Sequence[tuple[float, float]]) -> str:
        mapped_points = [svg_point(x_value, z_value) for x_value, z_value in points]
        commands = [f"M {fmt(mapped_points[0][0])} {fmt(mapped_points[0][1])}"]
        commands.extend(
            f"L {fmt(x_value)} {fmt(y_value)}" for x_value, y_value in mapped_points[1:]
        )
        commands.append("Z")
        return " ".join(commands)

    def line(x1: float, y1: float, x2: float, y2: float, class_name: str) -> str:
        return (
            f'<line class="{class_name}" x1="{fmt(x1)}" y1="{fmt(y1)}" '
            f'x2="{fmt(x2)}" y2="{fmt(y2)}" />'
        )

    def text(x_value: float, y_value: float, value: str, class_name: str) -> str:
        return f'<text class="{class_name}" x="{fmt(x_value)}" y="{fmt(y_value)}">{value}</text>'

    output_path.parent.mkdir(parents=True, exist_ok=True)

    dim_right_x = svg_point(max_radius, 0.0)[0] + 30.0
    dim_left_x = svg_point(-max_radius, 0.0)[0] - 30.0
    lower_dim_y = svg_point(0.0, vac.lower_lobe_center_z)[1]
    tip_dim_y = svg_point(0.0, tip_lobe_peak_z)[1]
    lower_left_x = svg_point(-lower_lobe_radius, vac.lower_lobe_center_z)[0]
    lower_right_x = svg_point(lower_lobe_radius, vac.lower_lobe_center_z)[0]
    tip_left_x = svg_point(-lower_lobe_radius, tip_lobe_peak_z)[0]
    tip_right_x = svg_point(lower_lobe_radius, tip_lobe_peak_z)[0]
    base_y = svg_point(0.0, 0.0)[1]
    top_y = svg_point(0.0, vac.stem_length)[1]
    lower_center_y = svg_point(0.0, vac.lower_lobe_center_z)[1]

    note_lines = (
        f"Assumed shaft dia: {vac.shaft_diameter:.1f} mm",
        f"Assumed base dia: {vac.base_diameter:.1f} mm",
        f"Assumed lower lobe length: {vac.lower_lobe_length:.1f} mm",
        f"Assumed tip lobe length: {vac.tip_lobe_length:.1f} mm",
    )
    note_y = origin_y + 34.0

    svg = "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
            "<defs>",
            '<marker id="arrow" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto-start-reverse">',
            '<path d="M 0 0 L 8 4 L 0 8 z" fill="#2e4c6d" />',
            "</marker>",
            "</defs>",
            "<style>",
            ".outline { fill: rgba(108, 160, 220, 0.18); stroke: #18344f; stroke-width: 2; }",
            ".center { stroke: #6f7f90; stroke-width: 1; stroke-dasharray: 5 4; }",
            ".guide { stroke: #b9c3cc; stroke-width: 1; stroke-dasharray: 4 4; }",
            ".dim { stroke: #2e4c6d; stroke-width: 1.4; marker-start: url(#arrow); marker-end: url(#arrow); }",
            ".ext { stroke: #8a99a8; stroke-width: 1; }",
            ".title { font: 700 18px Helvetica, Arial, sans-serif; fill: #13263b; }",
            ".label { font: 13px Helvetica, Arial, sans-serif; fill: #13263b; }",
            ".note { font: 12px Helvetica, Arial, sans-serif; fill: #314457; }",
            "</style>",
            text(24.0, 28.0, "Vac-U-Lock Stem Profile Review", "title"),
            text(24.0, 48.0, "Current proposal based on requested 65 mm stem and 25 mm lobes", "label"),
            f'<path class="outline" d="{path_d(outline_points)}" />',
            line(*svg_point(0.0, 0.0), *svg_point(0.0, vac.stem_length), "center"),
            line(svg_point(-max_radius - 4.0, vac.lower_lobe_center_z)[0], lower_center_y, svg_point(max_radius + 4.0, vac.lower_lobe_center_z)[0], lower_center_y, "guide"),
            line(svg_point(-max_radius - 4.0, tip_lobe_peak_z)[0], tip_dim_y, svg_point(max_radius + 4.0, tip_lobe_peak_z)[0], tip_dim_y, "guide"),
            line(svg_point(max_radius, 0.0)[0] + 8.0, base_y, dim_right_x, base_y, "ext"),
            line(svg_point(max_radius, vac.stem_length)[0] + 8.0, top_y, dim_right_x, top_y, "ext"),
            line(dim_right_x, base_y, dim_right_x, top_y, "dim"),
            text(dim_right_x + 10.0, ((base_y + top_y) / 2.0) - 4.0, f"{vac.stem_length:.1f} mm overall", "label"),
            line(svg_point(-max_radius, 0.0)[0] - 8.0, base_y, dim_left_x, base_y, "ext"),
            line(svg_point(-max_radius, vac.lower_lobe_center_z)[0] - 8.0, lower_center_y, dim_left_x, lower_center_y, "ext"),
            line(dim_left_x, base_y, dim_left_x, lower_center_y, "dim"),
            text(max(12.0, dim_left_x - 72.0), ((base_y + lower_center_y) / 2.0) - 4.0, f"{vac.lower_lobe_center_z:.1f} mm to lower lobe center", "label"),
            line(lower_left_x, lower_dim_y + 24.0, lower_right_x, lower_dim_y + 24.0, "dim"),
            line(lower_left_x, lower_dim_y + 6.0, lower_left_x, lower_dim_y + 24.0, "ext"),
            line(lower_right_x, lower_dim_y + 6.0, lower_right_x, lower_dim_y + 24.0, "ext"),
            text((lower_left_x + lower_right_x) / 2.0 - 30.0, lower_dim_y + 18.0, f"{vac.lobe_diameter:.1f} mm dia", "label"),
            line(tip_left_x, tip_dim_y - 24.0, tip_right_x, tip_dim_y - 24.0, "dim"),
            line(tip_left_x, tip_dim_y - 24.0, tip_left_x, tip_dim_y - 6.0, "ext"),
            line(tip_right_x, tip_dim_y - 24.0, tip_right_x, tip_dim_y - 6.0, "ext"),
            text((tip_left_x + tip_right_x) / 2.0 - 30.0, tip_dim_y - 30.0, f"{vac.lobe_diameter:.1f} mm dia", "label"),
            *(text(24.0, note_y + (index * 18.0), note_line, "note") for index, note_line in enumerate(note_lines)),
            "</svg>",
        ]
    )
    output_path.write_text(svg, encoding="utf-8")
    return output_path


def describe_configuration(
    profile: ToyProfile,
    config: BuildConfig,
    clincher_style: str,
) -> str:
    payload = {
        "profile": profile.to_dict(),
        "config": asdict(config),
        "derived": {
            "clincher_style": clincher_style,
            "resolved_clincher_top_z": config.clincher_top_z(profile),
            "wall_angle_deg": config.wall_angle_deg,
            "pin_hole_y": config.pin_hole_y,
            "lower_slot_center_y": config.lower_slot_center_y,
            "upper_slot_center_y": config.upper_slot_center_y,
            "harness_o_ring_boss_center_y": config.harness_o_ring_boss_center_y,
            "harness_o_ring_boss_start_y": config.harness_o_ring_boss_start_y,
            "harness_o_ring_boss_end_y": config.harness_o_ring_boss_end_y,
            "harness_o_ring_boss_top_z": config.harness_o_ring_boss_top_z,
            "adapter_start_y": config.adapter_start_y,
            "adapter_end_y": config.adapter_end_y,
            "toy_center_y": config.toy_center_y,
            "split_y": config.split_y,
            "track_vertical": config.track_vertical,
            "vac_u_lock_adapter_end_y": config.vac_u_lock_adapter_end_y,
            "vac_u_lock_adapter_roof_z": config.vac_u_lock_adapter_roof_z,
            "vac_u_lock_weld_z": config.vac_u_lock_weld_z,
        },
    }
    return json.dumps(payload, indent=2, sort_keys=True)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate the quick-change harness, stem adapter (Vac-U-Lock), "
            "clincher geometry, and named toy profile."
        )
    )
    parser.add_argument(
        "--profile",
        default="validation_mock",
        help="Toy profile name from toy_profiles.json or the built-in profiles.",
    )
    parser.add_argument(
        "--profile-file",
        type=Path,
        help="Optional JSON file containing additional or overriding toy profiles.",
    )
    parser.add_argument(
        "--config-file",
        type=Path,
        help=(
            "Optional JSON file containing build overrides for the harness, "
            "stem/Vac-U-Lock adapter, and clincher."
        ),
    )
    parser.add_argument(
        "--o-ring-boss-width",
        type=float,
        help="Override harness_o_ring_boss.boss_width in mm for this build.",
    )
    parser.add_argument(
        "--o-ring-boss-length",
        type=float,
        help="Override harness_o_ring_boss.boss_length in mm for this build.",
    )
    parser.add_argument(
        "--o-ring-boss-top-z-offset",
        type=float,
        help=(
            "Override harness_o_ring_boss.top_z_offset in mm for this build. "
            "Use negative values to lower the boss top."
        ),
    )
    parser.add_argument(
        "--o-ring-groove-depth",
        type=float,
        help="Override harness_o_ring_boss.groove_depth in mm for this build.",
    )
    parser.add_argument(
        "--stem-pitch-deg",
        "--pitch-deg",
        dest="stem_pitch_deg",
        type=float,
        help="Override vac_u_lock_adapter.pitch_deg in degrees for this build.",
    )
    parser.add_argument(
        "--clincher-style",
        choices=CLINCHER_STYLES,
        help="Override the configured clincher style for this build.",
    )
    parser.add_argument(
        "--compare-styles",
        action="store_true",
        help=(
            "Export the selected parts for every supported clincher style into "
            "sibling output directories and write a style comparison preview."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help=(
            "Output directory. Defaults to cad_out/<style> for a single build "
            "or cad_out/compare for style comparison."
        ),
    )
    parser.add_argument(
        "--formats",
        nargs="+",
        default=["step"],
        choices=("step", "stl", "3mf"),
        help="Part mesh/solid export formats.",
    )
    parser.add_argument(
        "--parts",
        nargs="+",
        default=["all"],
        choices=PART_CLI_CHOICES,
        help=(
            "Subset of parts to export. vac_u_lock_adapter is the stem adapter; "
            "stem_adapter is accepted as an alias."
        ),
    )
    parser.add_argument(
        "--preview-svg",
        action="store_true",
        help="Write a lightweight SVG preview with the selected parts laid out side by side.",
    )
    parser.add_argument(
        "--list-profiles",
        action="store_true",
        help="List available toy profile names and exit.",
    )
    parser.add_argument(
        "--describe",
        action="store_true",
        help="Print the resolved profile/config JSON before exporting.",
    )
    return parser


def list_profiles(profiles: Mapping[str, ToyProfile]) -> int:
    for name in sorted(profiles):
        description = profiles[name].description or "No description."
        print(f"{name}: {description}")
    return 0


def export_single_style_build(
    *,
    profile: ToyProfile,
    config: BuildConfig,
    clincher_style: str,
    selected_part_names: Sequence[str],
    formats: Sequence[str],
    output_dir: Path,
    preview_svg: bool,
) -> list[Path]:
    selected_parts = resolve_parts(build_parts(profile, config, clincher_style), selected_part_names)
    output_paths = export_parts(
        selected_parts,
        output_dir=output_dir,
        profile_name=slugify(profile.name),
        profile=profile,
        formats=formats,
    )
    if preview_svg:
        output_paths.append(
            export_preview_svg(
                selected_parts,
                output_path=output_dir / f"{slugify(profile.name)}_preview.svg",
                gap=config.build.preview_gap,
            )
        )
    return output_paths


def export_style_comparison_build(
    *,
    profile: ToyProfile,
    config: BuildConfig,
    selected_part_names: Sequence[str],
    formats: Sequence[str],
    output_dir: Path,
) -> list[Path]:
    output_paths: list[Path] = []
    for style in CLINCHER_STYLES:
        output_paths.extend(
            export_single_style_build(
                profile=profile,
                config=config,
                clincher_style=style,
                selected_part_names=selected_part_names,
                formats=formats,
                output_dir=output_dir / style,
                preview_svg=False,
            )
        )

    comparison_parts = build_style_comparison_parts(profile, config)
    output_paths.append(
        export_preview_svg(
            comparison_parts,
            output_path=output_dir / f"{slugify(profile.name)}_clincher_style_comparison.svg",
            gap=config.build.preview_gap,
        )
    )
    return output_paths


def run_cli(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    profiles = load_profiles(args.profile_file)
    if args.list_profiles:
        return list_profiles(profiles)

    if args.profile not in profiles:
        parser.error(
            f"Unknown profile '{args.profile}'. Use --list-profiles to see valid names."
        )

    base_config = load_build_config(args.config_file)
    profile = profiles[args.profile]
    config = resolve_build_config(base_config, profile)
    config = apply_cli_config_overrides(config, args)
    clincher_style = resolve_clincher_style(config, args.clincher_style)
    if args.describe:
        print(describe_configuration(profile, config, clincher_style))

    if args.compare_styles:
        output_dir = args.output_dir or Path("cad_out") / "compare"
        output_paths = export_style_comparison_build(
            profile=profile,
            config=config,
            selected_part_names=args.parts,
            formats=args.formats,
            output_dir=output_dir,
        )
    else:
        output_dir = args.output_dir or Path("cad_out") / clincher_style
        output_paths = export_single_style_build(
            profile=profile,
            config=config,
            clincher_style=clincher_style,
            selected_part_names=args.parts,
            formats=args.formats,
            output_dir=output_dir,
            preview_svg=args.preview_svg,
        )

    for output_path in output_paths:
        print(f"wrote {output_path}")

    return 0


def cq_editor_preview() -> None:
    show = globals().get("show_object")
    if show is None:
        return

    profile = BUILTIN_TOY_PROFILES["validation_mock"]
    config = resolve_build_config(BuildConfig(), profile)
    style = resolve_clincher_style(config, None)
    for name, part in build_parts(profile, config, style).items():
        show(part, name=name)


if __name__ == "__cq_main__":
    cq_editor_preview()


if __name__ == "__main__":
    raise SystemExit(run_cli(sys.argv[1:]))
