"""Configuration, toy profiles, derived geometry, and SolidCraft parameters.

Preserves compatibility with root build_config.json and toy_profiles.json,
adds Concept 2 integral push-down thumb latch configuration, and supports
optional fits.json tolerance overrides.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping

REPO_ROOT = Path(__file__).resolve().parent.parent
PROFILE_FILE_NAME = "toy_profiles.json"
CONFIG_FILE_NAME = "build_config.json"
CLINCHER_STYLES = ("organic_buttress", "legacy_rectangular")

COLOURS = {
    "slate": "#3a4a5a",      # harness plate
    "teal": "#2f7d86",       # clincher halves
    "amber": "#c87d2e",      # vac-u-lock adapter
    "coral": "#b85c54",      # mock toy reference body
    "sand": "#c4a875",       # fit test coupon & slider keys
    "steel": "#8e969e",      # optional legacy retaining pin
}


@dataclass(frozen=True)
class HarnessConfig:
    length: float = 128.0
    floor_z: float = 5.0
    wall_top_z: float = 10.0
    boss_top_z: float = 10.0
    bottom_width: float = 60.0
    top_width: float = 80.0
    rail_width: float = 7.5
    dovetail_horizontal: float = 5.0
    track_start_y: float = 7.5
    boss_length: float = 15.0
    pin_hole_diameter: float = 6.2
    pin_hole_y: float | None = 117.5
    pin_hole_z: float = 9.0
    pin_boss_enabled: bool = False
    slot_width: float = 2.5
    slot_length: float = 25.0
    slot_outer_offset: float = 2.5
    slot_margin_y: float = 10.0
    lower_slot_center_y: float | None = None
    upper_slot_center_y: float | None = 87.5
    corner_fillet_radius: float = 3.0
    top_fillet_radius: float = 2.0


@dataclass(frozen=True)
class HarnessLatchConfig:
    """Concept 2: One-piece print-in-place push-down cantilever thumb latch."""
    enabled: bool = True
    beam_root_y: float = 72.0
    beam_width: float = 16.0
    beam_thickness: float = 2.4
    slot_gap: float = 1.2
    catch_clearance_y: float = 0.25
    catch_height: float = 2.4
    catch_flat_length: float = 0.9
    ramp_length: float = 4.3
    undercut_x: float = 0.15
    pad_width: float = 20.0
    pad_scallop_gap: float = 1.2
    pad_end_inset: float = 0.8


@dataclass(frozen=True)
class HarnessORingBossConfig:
    enabled: bool = True
    center_y: float | None = None
    boss_width: float = 8.0
    boss_length: float = 15.0
    top_z_offset: float = -2.0
    fillet_radius: float = 2.0
    bottom_fillet: bool = False
    groove_diameter: float = 4.0
    groove_depth: float = 4.0
    groove_center_offset_x: float = 3.0


@dataclass(frozen=True)
class AdapterConfig:
    side_clearance: float = 0.20
    pin_gap: float = 2.0
    z_clearance: float = 0.10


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
    pitch_deg: float = -5.0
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
    harness_latch: HarnessLatchConfig = field(default_factory=HarnessLatchConfig)
    harness_o_ring_boss: HarnessORingBossConfig = field(default_factory=HarnessORingBossConfig)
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
        return self.harness_o_ring_boss_center_y - (self.harness_o_ring_boss.boss_length / 2.0)

    @property
    def harness_o_ring_boss_end_y(self) -> float:
        return self.harness_o_ring_boss_center_y + (self.harness_o_ring_boss.boss_length / 2.0)

    @property
    def harness_o_ring_boss_top_z(self) -> float:
        return self.harness_top_z_at(self.harness_o_ring_boss_center_y) + self.harness_o_ring_boss.top_z_offset

    @property
    def adapter_start_y(self) -> float:
        return self.harness.track_start_y

    @property
    def adapter_end_y(self) -> float:
        return self.pin_hole_y - (self.harness.pin_hole_diameter / 2.0) - self.adapter.pin_gap

    @property
    def latch_catch_y(self) -> float:
        return self.adapter_end_y + self.harness_latch.catch_clearance_y

    @property
    def latch_beam_z_bot(self) -> float:
        return self.harness.floor_z - self.harness_latch.beam_thickness

    @property
    def latch_free_length(self) -> float:
        return self.latch_catch_y - self.harness_latch.beam_root_y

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

    @property
    def vac_u_lock_dome_y(self) -> float:
        return self.adapter_start_y + (
            (self.vac_u_lock_adapter_end_y - self.adapter_start_y) * self.vac_u_lock_adapter.dome_y_pct
        )

    def outer_x(self, y_value: float) -> float:
        return (self.harness.bottom_width / 2.0) + (self.width_delta * (y_value / self.harness.length))

    def track_floor_x(self, y_value: float) -> float:
        return self.outer_x(y_value) - self.harness.rail_width

    def track_roof_x(self, y_value: float) -> float:
        return self.track_floor_x(y_value) - self.harness.dovetail_horizontal

    def harness_top_z_at(self, y_value: float) -> float:
        if self.harness.pin_boss_enabled:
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
            raise ValueError("Harness slot_length must be at least slot_width.")
        if self.track_vertical <= 0:
            raise ValueError("Harness wall_top_z must be above floor_z.")
        if self.adapter_end_y <= self.adapter_start_y:
            raise ValueError("Adapter length collapsed.")
        if self.vac_u_lock_adapter_end_y <= self.adapter_start_y:
            raise ValueError("Vac-u-lock adapter length collapsed.")
        if self.clincher.style not in CLINCHER_STYLES:
            raise ValueError(f"Clincher style must be one of {', '.join(CLINCHER_STYLES)}.")
        if self.harness_latch.enabled:
            if not (0.5 <= self.harness_latch.beam_thickness < self.harness.floor_z):
                raise ValueError("Latch beam_thickness must leave positive deflection clearance below floor_z.")
            if self.latch_beam_z_bot < self.harness_latch.catch_height:
                raise ValueError(
                    "Latch deflection pocket (floor_z - beam_thickness) must be >= catch_height so the catch clears."
                )
            if self.latch_free_length <= 15.0:
                raise ValueError("Latch cantilever beam is too short for elastic PLA flexing.")
        if self.harness_o_ring_boss.enabled:
            lower_slot_end_y = self.lower_slot_center_y + (self.harness.slot_length / 2.0)
            upper_slot_start_y = self.upper_slot_center_y - (self.harness.slot_length / 2.0)
            if self.harness_o_ring_boss_start_y < lower_slot_end_y:
                raise ValueError("Harness o-ring boss overlaps the lower webbing slot.")
            if self.harness_o_ring_boss_end_y > upper_slot_start_y:
                raise ValueError("Harness o-ring boss overlaps the upper webbing slot.")
            if self.harness_o_ring_boss.groove_depth >= self.harness_o_ring_boss_top_z:
                raise ValueError("Harness o-ring groove_depth must be less than boss top z.")
            groove_r = self.harness_o_ring_boss.groove_diameter / 2.0
            if self.harness_o_ring_boss.groove_center_offset_x <= groove_r:
                raise ValueError("Harness o-ring groove breaks through inner wall.")
            if self.harness_o_ring_boss.groove_center_offset_x + groove_r >= self.harness_o_ring_boss.boss_width:
                raise ValueError("Harness o-ring groove exceeds boss width.")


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
        if self.total_height <= self.shaft_height:
            raise ValueError(f"Profile {self.name} total_height must be above shaft_height.")
        if self.neck_height <= self.straight_height:
            raise ValueError(f"Profile {self.name} neck_height must be above straight_height.")

    @property
    def resolved_opening_diameter(self) -> float:
        return self.neck_diameter if self.opening_diameter is None else self.opening_diameter


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "profile"


def load_json_file(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def merge_nested_dicts(base: Mapping[str, Any], overrides: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overrides.items():
        current_value = merged.get(key)
        if isinstance(current_value, dict) and isinstance(value, Mapping):
            merged[key] = merge_nested_dicts(current_value, value)
        else:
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
        harness_latch=HarnessLatchConfig(**dict(normalized.get("harness_latch", {}))),
        harness_o_ring_boss=HarnessORingBossConfig(**dict(normalized.get("harness_o_ring_boss", {}))),
        adapter=AdapterConfig(**dict(normalized.get("adapter", {}))),
        clincher=ClincherConfig(**dict(normalized.get("clincher", {}))),
        vac_u_lock_adapter=VacULockAdapterConfig(**dict(normalized.get("vac_u_lock_adapter", {}))),
        build=BuildSettings(**dict(normalized.get("build", {}))),
    )


def load_build_config(config_file: Path | None = None) -> BuildConfig:
    config = BuildConfig()
    path = config_file or (REPO_ROOT / CONFIG_FILE_NAME)
    if path.exists():
        merged = merge_nested_dicts(asdict(config), load_json_file(path))
        config = build_config_from_dict(merged)
    config.validate()
    return config


def load_profiles(profile_file: Path | None = None) -> dict[str, ToyProfile]:
    path = profile_file or (REPO_ROOT / PROFILE_FILE_NAME)
    payload = load_json_file(path)
    raw = payload.get("profiles", payload)
    profiles = {name: ToyProfile.from_dict(name, data) for name, data in raw.items()}
    for profile in profiles.values():
        profile.validate()
    return profiles


def resolve_build_config(base_config: BuildConfig, profile: ToyProfile) -> BuildConfig:
    if not profile.build_overrides:
        cfg = base_config
    else:
        merged = merge_nested_dicts(asdict(base_config), profile.build_overrides)
        cfg = build_config_from_dict(merged)
    top_z = cfg.clincher_top_z(profile)
    if not cfg.harness.floor_z < cfg.clincher.shoulder_z < top_z:
        raise ValueError("shoulder_z must sit between harness floor_z and resolved clincher top.")
    cfg.validate()
    return cfg


def apply_fits_overrides(config: BuildConfig, fits: Mapping[str, float]) -> BuildConfig:
    """Apply flat fits.json keys to BuildConfig."""
    if not fits:
        return config
    harness = config.harness
    latch = config.harness_latch
    o_ring = config.harness_o_ring_boss
    adapter = config.adapter
    vac = config.vac_u_lock_adapter

    for key, val in fits.items():
        if key == "side_clearance":
            adapter = replace(adapter, side_clearance=float(val))
            vac = replace(vac, side_clearance=float(val))
        elif key == "clincher_side_clearance":
            adapter = replace(adapter, side_clearance=float(val))
        elif key == "vac_side_clearance":
            vac = replace(vac, side_clearance=float(val))
        elif key == "clincher_z_clearance":
            adapter = replace(adapter, z_clearance=float(val))
        elif key == "vac_z_clearance":
            vac = replace(vac, z_clearance=float(val))
        elif key == "latch_beam_thickness":
            latch = replace(latch, beam_thickness=float(val))
        elif key == "latch_catch_height":
            latch = replace(latch, catch_height=float(val))
        elif key == "latch_catch_clearance_y":
            latch = replace(latch, catch_clearance_y=float(val))
        elif key == "pin_hole_diameter":
            harness = replace(harness, pin_hole_diameter=float(val))
        elif key == "pin_gap":
            adapter = replace(adapter, pin_gap=float(val))
            vac = replace(vac, pin_gap=float(val))
        elif key == "slot_width":
            harness = replace(harness, slot_width=float(val))
        elif key == "o_ring_groove_diameter":
            o_ring = replace(o_ring, groove_diameter=float(val))
        elif key == "o_ring_groove_depth":
            o_ring = replace(o_ring, groove_depth=float(val))
        elif key == "stem_pitch_deg":
            vac = replace(vac, pitch_deg=float(val))
        else:
            raise ValueError(
                f"Unknown fits.json key '{key}'. Supported keys: side_clearance, "
                "clincher_side_clearance, vac_side_clearance, clincher_z_clearance, "
                "vac_z_clearance, latch_beam_thickness, latch_catch_height, "
                "latch_catch_clearance_y, pin_hole_diameter, pin_gap, slot_width, "
                "o_ring_groove_diameter, o_ring_groove_depth, stem_pitch_deg."
            )

    updated = replace(
        config,
        harness=harness,
        harness_latch=latch,
        harness_o_ring_boss=o_ring,
        adapter=adapter,
        vac_u_lock_adapter=vac,
    )
    updated.validate()
    return updated


def register_solidcraft_params(sc, config: BuildConfig, profile: ToyProfile) -> dict[str, Any]:
    """Declare core parametric SolidCraft dimensions so generated .solidcraft files stay editable."""
    h = config.harness
    lt = config.harness_latch
    a = config.adapter
    v = config.vac_u_lock_adapter
    return {
        "harness_length": sc.param("harness_length", h.length, "Harness overall Y length"),
        "floor_z": sc.param("floor_z", h.floor_z, "Dovetail track floor height"),
        "wall_top_z": sc.param("wall_top_z", h.wall_top_z, "Harness main wall top height"),
        "boss_top_z": sc.param("boss_top_z", h.boss_top_z, "Optional legacy rear pin boss top height"),
        "pin_hole_d": sc.param("pin_hole_d", h.pin_hole_diameter, "Optional legacy retaining pin bore diameter"),
        "latch_beam_t": sc.param("latch_beam_t", lt.beam_thickness, "Integral thumb-latch cantilever thickness"),
        "latch_catch_h": sc.param("latch_catch_h", lt.catch_height, "Latch catch height above track floor"),
        "side_clearance": sc.param("side_clearance", a.side_clearance, "Dovetail slider side clearance"),
        "clincher_z_clearance": sc.param("clincher_z_clearance", a.z_clearance, "Clincher dovetail Z clearance"),
        "vac_z_clearance": sc.param("vac_z_clearance", v.z_clearance, "Vac-U-Lock dovetail Z clearance"),
        "corner_fillet_r": sc.param("corner_fillet_r", h.corner_fillet_radius, "Harness vertical corner fillet"),
        "top_fillet_r": sc.param("top_fillet_r", h.top_fillet_radius, "Harness top perimeter fillet"),
        "clincher_top_z": sc.param("clincher_top_z", config.clincher_top_z(profile), "Clincher overall top Z"),
    }


def describe_configuration(profile: ToyProfile, config: BuildConfig, clincher_style: str) -> str:
    payload = {
        "profile": profile.to_dict(),
        "config": asdict(config),
        "derived": {
            "clincher_style": clincher_style,
            "resolved_clincher_top_z": config.clincher_top_z(profile),
            "wall_angle_deg": config.wall_angle_deg,
            "lower_slot_center_y": config.lower_slot_center_y,
            "upper_slot_center_y": config.upper_slot_center_y,
            "harness_o_ring_boss_center_y": config.harness_o_ring_boss_center_y,
            "harness_o_ring_boss_start_y": config.harness_o_ring_boss_start_y,
            "harness_o_ring_boss_end_y": config.harness_o_ring_boss_end_y,
            "harness_o_ring_boss_top_z": config.harness_o_ring_boss_top_z,
            "adapter_start_y": config.adapter_start_y,
            "adapter_end_y": config.adapter_end_y,
            "latch_catch_y": config.latch_catch_y,
            "latch_beam_z_bot": config.latch_beam_z_bot,
            "latch_free_length": config.latch_free_length,
            "toy_center_y": config.toy_center_y,
            "split_y": config.split_y,
            "track_vertical": config.track_vertical,
            "vac_u_lock_adapter_end_y": config.vac_u_lock_adapter_end_y,
            "vac_u_lock_adapter_roof_z": config.vac_u_lock_adapter_roof_z,
            "vac_u_lock_weld_z": config.vac_u_lock_weld_z,
            "vac_u_lock_dome_y": config.vac_u_lock_dome_y,
        },
    }
    return json.dumps(payload, indent=2, sort_keys=True)
