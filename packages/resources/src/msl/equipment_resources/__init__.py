"""Custom resources for communicating with equipment."""

from __future__ import annotations

from . import avantes, cmi, electron_dynamics, isotech, mks, nkt, optosigma
from .__about__ import __version__, version_tuple
from .aim_tti import MXSeries
from .avantes import AvaSpec
from .cmi import SIA3
from .dataray import DataRay
from .electron_dynamics import TCSeries
from .energetiq import EQ99
from .greisinger import GMH3000
from .high_finesse import HighFinesse, high_finesse_callback
from .isotech import MilliK
from .mks import PR4000B
from .nkt import NKT, NKTDLL, SuperK
from .omega import ITHX
from .optosigma import SHOT702
from .optronic_labs import OL756, OLxxA
from .picotech import PT104, PicoScope, picoscope
from .princeton_instruments import PrincetonInstruments, SpectraPro
from .raicol import RaicolTEC
from .thorlabs import BSC, K10CR, KDC, KSC, KST, LTS, MFF, FWxx2C
from .vaisala import PTB330, PTU300

__all__: list[str] = [
    "BSC",
    "EQ99",
    "GMH3000",
    "ITHX",
    "K10CR",
    "KDC",
    "KSC",
    "KST",
    "LTS",
    "MFF",
    "NKT",
    "NKTDLL",
    "OL756",
    "PR4000B",
    "PT104",
    "PTB330",
    "PTU300",
    "SHOT702",
    "SIA3",
    "AvaSpec",
    "DataRay",
    "FWxx2C",
    "HighFinesse",
    "MXSeries",
    "MilliK",
    "OLxxA",
    "PicoScope",
    "PrincetonInstruments",
    "RaicolTEC",
    "SpectraPro",
    "SuperK",
    "TCSeries",
    "__version__",
    "avantes",
    "cmi",
    "electron_dynamics",
    "high_finesse_callback",
    "isotech",
    "mks",
    "nkt",
    "optosigma",
    "picoscope",
    "version_tuple",
]
