# SPDX-License-Identifier: MIT
"""Catalog entries: materials, packing recipes, specimens, protocols (ARCH-5).

People write them as TOML files in `catalog/<kind>/<name>.toml`, and studies
refer to them by name. Each schema covers what M1 needs; the others come
with the code that uses them: pores (§2.1), another contact model (ARCH-4),
calibrated materials (CAL-4), packing methods and other protocols.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal

from pydantic import Field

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
    """Tensile strength of the contacts (YADE: `CpmMat.sigmaT`)."""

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


class PackingRecipe(Model):
    """How a packing is made, apart from its seed (§2.1, EXP-8).

    The generation method and its settings come with the packing code.
    """

    shape: Box
    """The specimen's shape, which the particles fill."""

    particles: Particles
    """The particles' sizes."""


class Specimen(Model):
    """What a run tests: a packing, and the material of its particles (§2.1)."""

    packing: CatalogName
    """The packing recipe, by catalog name."""

    material: CatalogName
    """The material, by catalog name: exactly one for now (CONCEPT-3)."""


class UniaxialCompression(Model):
    """A test protocol: uniaxial compression along z (§2.1).

    The test stops at a strain limit, or once the stress has fallen past
    its peak, whichever comes first.
    """

    loading: Literal["uniaxial-compression"]
    """The loading type: `uniaxial-compression`."""

    strain_rate: Annotated[PerSecond, Field(lt=0)]
    """Axial strain rate: negative, since the specimen shortens."""

    stop_strain: Annotated[Dimensionless, Field(lt=0)]
    """The test stops when the axial strain reaches this value."""

    stop_after_peak: Annotated[Dimensionless, Field(gt=0, lt=1)]
    """After the peak, the test stops when the axial stress falls to this
    fraction of the peak stress."""

    max_steps: Annotated[Integer, Field(gt=0)]
    """Step limit: a run that reaches it fails (EXP-11)."""

    record_every: Annotated[Integer, Field(gt=0)]
    """Measurements are recorded every this many steps, never by clock time
    (YADE: `iterPeriod`, REPRO-4)."""
