# SPDX-License-Identifier: MIT
"""Catalog entries: materials, packing recipes, specimens, protocols (ARCH-5).

People write them as TOML files in `catalog/<kind>/<name>.toml`, and studies
refer to them by name. Each schema covers what M1 needs; the others come
with the code that uses them: pores (§2.1), another contact model (ARCH-4),
calibrated materials (CAL-4), other packing methods and other protocols.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from forge_yade.schemas.base import (
    CatalogName,
    Dimensionless,
    Integer,
    KilogramPerCubicMetre,
    Metre,
    Model,
    Pascal,
    PerSecond,
    Radian,
    Text,
)
from forge_yade.schemas.study import Numerics


class Literature(Model):
    """Values taken from published work, and not calibrated (§12.1)."""

    kind: Literal["literature"]
    """Where the values come from: `literature`, for now."""

    references: Annotated[list[Text], Field(min_length=1)]
    """The works the values come from: DOIs, or full citations."""


class CpmValues(Model):
    """A material's values for one YADE contact model: what a run hashes.

    Only CPM, YADE's concrete particle model, for now (ARCH-4). Every CPM
    setting not listed here keeps YADE's default, which the environment ID
    fixes (ARCH-3).
    """

    contact_model: Literal["cpm"]
    """The YADE contact model whose values these are: `cpm`."""

    young: Annotated[Pascal, Field(gt=0)]
    """Young's modulus of the contacts (YADE: `CpmMat.young`)."""

    poisson: Annotated[Dimensionless, Field(ge=0)]
    """Ratio of shear to normal contact stiffness (YADE: `CpmMat.poisson`)."""

    friction_angle: Annotated[Radian, Field(ge=0, lt=math.pi / 2)]
    """Friction angle of the contacts (YADE: `CpmMat.frictionAngle`)."""

    sigma_t: Annotated[Pascal, Field(gt=0)]
    """Initial cohesion of the contacts in shear (YADE: `CpmMat.sigmaT`).

    Not their tensile strength: in tension a contact peaks at `young` times
    `eps_crack_onset`, whatever this value."""

    eps_crack_onset: Annotated[Dimensionless, Field(gt=0)]
    """Normal strain at which contacts start to crack (YADE: `CpmMat.epsCrackOnset`)."""

    rel_ductility: Annotated[Dimensionless, Field(gt=0)]
    """Ductility of the contacts in tension, relative to `eps_crack_onset`
    (YADE: `CpmMat.relDuctility`)."""

    density: Annotated[KilogramPerCubicMetre, Field(gt=0)]
    """Density of the particles (YADE: `CpmMat.density`)."""

    interaction_radius: Annotated[Dimensionless, Field(ge=1)]
    """When the specimen is built, particles closer than this many times the
    sum of their radii are bonded (YADE: `interactionDetectionFactor` and
    `aabbEnlargeFactor`)."""


class Material(CpmValues):
    """A material: values for one YADE contact model, and where they come from."""

    origin: Literature
    """Where the values come from (§2.1)."""


class Box(Model):
    """A rectangular box, aligned with the axes."""

    kind: Literal["box"]
    """The shape: `box`, for now."""

    dimensions: Annotated[
        list[Annotated[Metre, Field(gt=0)]], Field(min_length=3, max_length=3)
    ]
    """The box's edge lengths along x, y and z."""


class Particles(Model):
    """The particles' sizes: radii spread uniformly around a mean."""

    radius: Annotated[Metre, Field(gt=0)]
    """Mean radius."""

    relative_spread: Annotated[Dimensionless, Field(ge=0, lt=1)]
    """Radii spread uniformly over `radius * (1 ± relative_spread)`; 0 gives
    one size (YADE: `rRelFuzz`)."""


class Frictional(Model):
    """Contacts' settings: linear elastic, with Coulomb friction.

    YADE: `FrictMat`, with the `Law2_ScGeom_FrictPhys_CundallStrack` law.
    """

    young: Annotated[Pascal, Field(gt=0)]
    """Young's modulus of the contacts (YADE: `FrictMat.young`)."""

    poisson: Annotated[Dimensionless, Field(ge=0)]
    """Ratio of shear to normal contact stiffness (YADE: `FrictMat.poisson`)."""

    friction_angle: Annotated[Radian, Field(ge=0, lt=math.pi / 2)]
    """Friction angle of the contacts (YADE: `FrictMat.frictionAngle`)."""

    density: Annotated[KilogramPerCubicMetre, Field(gt=0)]
    """Density of the particles (YADE: `FrictMat.density`)."""


class Growth(Model):
    """A packing method: spheres grown inside the box (decision 0009).

    YADE's `makeCloud` places the spheres in the box, their radii scaled by
    `start_scale`, at positions drawn from the packing's seed. Their number is
    the one that gives `solid_fraction`, to the nearest sphere. Their radii
    then grow to their final size in `growth_steps` equal ratios, inside
    walls on the box's faces, with `relax_steps` steps after each. Then the
    packing relaxes, `relax_steps` at a time, until the unbalanced force is
    at most `max_unbalanced` or nothing touches: with no contacts there's no
    force to balance. A packing fails if `makeCloud` can't place every
    sphere, or if it reaches `max_steps` first (EXP-11).
    """

    kind: Literal["growth"]
    """The method: `growth`, for now."""

    solid_fraction: Annotated[Dimensionless, Field(gt=0, lt=1)]
    """The spheres' volume over the box's, which sets how many there are:
    the packing density (CAL-6)."""

    start_scale: Annotated[Dimensionless, Field(gt=0, lt=1)]
    """The spheres' radii when they're placed, as a fraction of their final
    radii."""

    growth_steps: Annotated[Integer, Field(ge=1)]
    """How many equal ratios the radii grow in."""

    relax_steps: Annotated[Integer, Field(ge=1)]
    """Steps run after each growth, and between checks of the relaxation."""

    max_unbalanced: Annotated[Dimensionless, Field(gt=0)]
    """The relaxation ends once the unbalanced force is at most this: the
    mean force on the spheres over the mean contact force (YADE:
    `unbalancedForce`)."""

    max_steps: Annotated[Integer, Field(gt=0)]
    """Step limit, growth included: a packing that reaches it fails
    (EXP-11)."""

    numerics: Numerics
    """The numerical settings of the compaction."""

    contacts: Frictional
    """The contacts' settings during the compaction: the packing's own, not a
    material's (§2.1)."""

    @model_validator(mode="after")
    def _growth_within_the_limit(self) -> Self:
        if self.growth_steps * self.relax_steps >= self.max_steps:
            message = "the growth alone would reach max_steps (EXP-11)"
            raise ValueError(message)
        return self


class PackingRecipe(Model):
    """How a packing is made, apart from its seed (§2.1, EXP-8)."""

    shape: Box
    """The specimen's shape, which the particles fill."""

    particles: Particles
    """The particles' sizes."""

    method: Growth
    """How the particles are placed (decision 0009)."""


class Specimen(Model):
    """What a run tests: a packing, and the material of its particles (§2.1)."""

    packing: CatalogName
    """The packing recipe, by catalog name."""

    material: CatalogName
    """The material, by catalog name: exactly one for now (CONCEPT-3)."""


class Platens(Model):
    """Rigid platens, and their contacts with the spheres (decision 0011).

    YADE: `FrictMat`. Each contact's normal stiffness is the harmonic mean of
    the platen's and the material's Young's moduli times the radius, and its
    friction angle the smaller of the two.
    """

    young: Annotated[Pascal, Field(gt=0)]
    """Young's modulus of the platens' contacts (YADE: `FrictMat.young`)."""

    poisson: Annotated[Dimensionless, Field(ge=0)]
    """Ratio of shear to normal contact stiffness (YADE: `FrictMat.poisson`)."""

    friction_angle: Annotated[Radian, Field(ge=0, lt=math.pi / 2)]
    """Friction angle of the platens; 0 makes them frictionless (YADE:
    `FrictMat.frictionAngle`)."""


class UniaxialCompression(Model):
    """A test protocol: uniaxial compression along z between platens (§2.1).

    The platens start touching the outermost spheres, then move toward each
    other, each at half the strain rate times the initial height; the sides
    are free (decision 0011). The test stops at a strain limit, or once the
    stress has fallen past its peak, whichever comes first. While the platens
    are still reaching the first spheres, a falling stress isn't a peak, so
    `seating_strain` says when the second stop starts (decision 0016).
    """

    loading: Literal["uniaxial-compression"]
    """The loading type: `uniaxial-compression`."""

    platens: Platens
    """The platens that load the specimen."""

    strain_rate: Annotated[PerSecond, Field(lt=0)]
    """Axial strain rate: negative, since the specimen shortens."""

    stop_strain: Annotated[Dimensionless, Field(lt=0)]
    """The test stops when the axial strain reaches this value."""

    stop_after_peak: Annotated[Dimensionless, Field(gt=0, lt=1)]
    """After the peak, the test stops once the axial stress falls strictly
    below this fraction of the largest stress so far."""

    seating_strain: Annotated[Dimensionless, Field(lt=0)] | None = None
    """`stop_after_peak` applies once the axial strain has reached this value,
    when the platens are seated on the specimen. Runs from before decision
    0016 don't have it: unset, `stop_after_peak` applies from the start.
    Studies must set it."""

    max_steps: Annotated[Integer, Field(gt=0)]
    """Step limit: a run that reaches it fails (EXP-11)."""

    record_every: Annotated[Integer, Field(gt=0)]
    """Measurements are recorded every this many steps, never by clock time
    (YADE: `iterPeriod`, REPRO-4)."""

    @model_validator(mode="after")
    def _seated_before_the_stop(self) -> Self:
        if self.seating_strain is not None and self.seating_strain <= self.stop_strain:
            message = "the test would reach stop_strain before seating_strain"
            raise ValueError(message)
        return self
