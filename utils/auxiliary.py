# -*- coding: utf-8 -*-
"""
Created on Sat Jun 20 23:58:36 2026

@author: morit
"""

# Is this helpful to keep the user folder the same if executed in test e.g.?
from PySide6.QtCore import QCoreApplication

QCoreApplication.setOrganizationName("SmoereApps")
QCoreApplication.setApplicationName("FancyFit")

from PySide6.QtCore import QStandardPaths
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
import sys
from collections.abc import Callable

import sympy as sp
import numpy as np
from numpy import typing as npt

from utils.models import FUNCTIONS
from utils.generate_test_data import generate_test_data

# Add personal modules:
if str(Path(__file__).parent.parent) not in sys.path:
    sys.path.append(str(Path(__file__).parent.parent))
from utils.logger import add_logger

logger = add_logger(__name__)


@dataclass
class data_object:
    test_data: bool = False
    scaling_factors: tuple = (1, 1, 1)
    x_full: npt.NDArray | None = None
    y_full: npt.NDArray | None = None
    z_full: npt.NDArray | None = None
    x: npt.NDArray | None = None
    y: npt.NDArray | None = None
    z: npt.NDArray | None = None
    x_fit: npt.NDArray | None = None
    y_fit: npt.NDArray | None = None
    z_fit: npt.NDArray | None = None
    DADS: npt.NDArray | None = None

    def __post_init__(self):
        if self.test_data:
            try:
                self.x, self.y, self.z, _ = generate_test_data()
            except Exception as e:
                raise ValueError(
                    "Could not load testdata. Specify path in settings.json"
                ) from e

        if self.x is None or self.y is None or self.z is None:
            return  # empty object; everything stays None

        self.x_full = self.x.copy()
        self.y_full = self.y.copy()
        self.z_full = self.z.copy()

        sx, sy, sz = self.scaling_factors
        self.x = self.x_full * sx
        self.y = self.y_full * sy
        self.z = self.z_full * sz

        self.check_data()

        self.x_fit = self.x.copy()
        self.y_fit = self.y.copy()
        self.z_fit = np.full(self.z.shape, np.nan)
        self.residuum = np.full(self.z.shape, np.nan)
        self.DADS = np.full((self.no_comps, self.y_fit.size), np.nan)

    def check_data(self):
        if self.z.shape == (np.squeeze(self.x.shape), np.squeeze(self.y.shape)):
            pass
        elif self.z.shape == (np.squeeze(self.y.shape), np.squeeze(self.x.shape)):
            self.z = self.z.T
            self.z_full = self.z_full.T
        else:
            raise ValueError(
                f"Loading Data failed: Z-shape ({self.z.shape}) should be (x-shape,y-shape) (({self.x.shape},{self.y.shape}))"
            )

    def cut_data(self, x_low=None, x_high=None, y_low=None, y_high=None):
        ixlow = np.argmax(self.x_full > float(x_low))
        ixhigh = np.argmax(self.x_full > float(x_high))
        iylow = np.argmax(self.y_full > float(y_low))
        iyhigh = np.argmax(self.y_full > float(y_high))
        if ixhigh == 0:
            ixhigh = len(self.x_full)
        if iyhigh == 0:
            iyhigh = len(self.y_full)
        self.x = self.x_full[ixlow:ixhigh] * self.scaling_factors[0]
        self.y = self.y_full[iylow:iyhigh] * self.scaling_factors[1]
        self.z = self.z_full[ixlow:ixhigh, iylow:iyhigh] * self.scaling_factors[2]

        return self

    @property
    def no_comps(self):
        if isinstance(self.DADS, np.ndarray):
            return self.DADS.shape[0]
        else:
            return 1


@dataclass
class fancyfitSettings:
    def __init__(self):

        self.user_dir = Path(
            QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.AppLocalDataLocation
            )
        )
        self.settings_file = self.user_dir / "settings.json"

        self.load()

    def to_dict(self):
        return {
            k: v
            for k, v in self.__dict__.items()
            if k not in ["user_dir", "settings_file"]
        }

    def load(self):
        try:
            if self.settings_file.exists():
                with open(self.settings_file, "r") as f:
                    data = json.load(f)
                    self.__dict__.update(data)
            else:
                self.default()
                self.save()
                logger.info(f"User settings file created:\n {str(self.settings_file)}")
        except Exception as e:
            self.default()
            logger.exception("Failed to load user settings.")
            logger.info(f"Failed to load user settings. Using defaults instead.\n {e}")

    def save(self):
        self.user_dir.mkdir(parents=True, exist_ok=True)
        with open(self.settings_file, "w") as f:
            json.dump(self.to_dict(), f, indent=4)

    def default(self):
        self.scaling_factor_z = 1000
        self.scaling_factor_x = 1
        self.scaling_factor_y = 1
        self.fit_iterations = 3
        self.z_3Dstretch = 2.5
        self.plot_style = "linlog"
        self.axes_break = "auto"
        self.x_label = "dt"
        self.y_label = "wl"
        self.z_label = "signal"
        self.x_unit = "ps"
        self.y_unit = "nm"
        self.z_unit = "\u0394mOD"
        self.x_name = "Kinetics"
        self.y_name = "Spectra"
        self.fit_mode = "global"
        self.default_method = "Powell"
        self.use_irf = ""
        self.default_funs = ["exp_decay", "exp_decay"]
        # self.use_testdata = False #TODO: deprecated. Remove when everything works
        self.z_data_path = str(Path(Path(__file__).parent.parent, "Data", "signal.txt"))
        self.y_data_path = str(Path(Path(__file__).parent.parent, "Data", "wl.txt"))
        self.x_data_path = str(Path(Path(__file__).parent.parent, "Data", "t.txt"))

        self.z_testdata_path = str(
            Path(Path(__file__).parent.parent, "Test Data", "signal.txt")
        )
        self.y_testdata_path = str(
            Path(Path(__file__).parent.parent, "Test Data", "wl.txt")
        )
        self.x_testdata_path = str(
            Path(Path(__file__).parent.parent, "Test Data", "t.txt")
        )


# =============================================================================
# =============================================================================
# =============================================================================
# =============================================================================


@dataclass
class fitFunction:
    name: str
    expr: str
    parm_names: list[str]
    p0: list[float]
    p_lower: list[float]
    p_upper: list[float]
    common_parms: list[str]
    func: Callable = field(init=False, repr=False)
    labels: list[str] | None = None

    def __post_init__(self):
        parms = ["x"]
        for parm in self.parm_names:
            parms.append(sp.symbols(parm))
        expr = sp.sympify(self.expr)
        self.func = sp.lambdify(parms, expr, modules=[FUNCTIONS, "numpy"])

        if self.labels:
            self.labels = list(self.labels)
        else:
            self.labels = list(self.parm_names)

    def to_dict(self):
        return {k: v for k, v in asdict(self).items() if k != "func"}

    def copy(self, p0, p_lower, p_upper, labels: list[str] | None = None):
        """creates a copy of this fitFunction Object with different parameter settings"""
        return fitFunction(
            self.name,
            self.expr,
            self.parm_names,
            p0,
            p_lower,
            p_upper,
            self.common_parms,
            labels=labels,
        )


# def conv(y, yc): #TODO: Is this needed? Rather use the conv function from fittoolkit
#     yc = np.asarray(yc, dtype=float)
#     yc = yc / np.sum(yc) #normalize convolution function
#     y_conv = np.convolve(y, yc, mode="full")
#     # center kernel
#     k = len(yc) // 2
#     return y_conv[k:k + len(y)]


class FitFunctions:
    def __init__(self):
        self.user_dir = Path(
            QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.AppLocalDataLocation
            )
        )
        self.functions_file = self.user_dir / "FitFunctions.json"
        self.funs = {}

        self.load()

    #
    def from_dict(self, funs):
        for name, value in funs.items():
            self.funs[name] = fitFunction(
                name,
                value["expr"],
                value["parm_names"],
                value["p0"],
                value["p_lower"],
                value["p_upper"],
                value["common_parms"],
            )
            # self.__dict__.setdefault(name,self.funs[name]) #I think I want to change the architecture here. See if that makes sense with how functions are called. Just make sure all old references in the code are replaced before removing the old .funs['funname'] structure

    def names(self):
        return list(self.funs.keys())

    def new_function(self, fitFunction_obj):
        self.funs[fitFunction_obj.name] = fitFunction_obj

    def load(self):
        try:
            if self.functions_file.exists():
                pass
                with open(self.functions_file, "r") as f:
                    user_funcs = json.load(f)
                    self.from_dict(user_funcs)
            else:
                self.default()
                self.save()
                logger.info(f"User functions file created:\n {self.functions_file}")
        except Exception as e:
            self.default()
            logger.exception("Failed to load user user functions.")
            logger.info(
                f"Failed to load user user functions. Using defaults instead.\n {e}"
            )

    def save(self):
        self.user_dir.mkdir(parents=True, exist_ok=True)
        out_dict = {}
        for key, value in self.funs.items():
            out_dict[key] = value.to_dict()

        with open(self.functions_file, "w") as f:
            json.dump(out_dict, f, indent=4)

    def default(self):

        irf = "gauss(x, 0, fwhm, 1)"  # gauss that only allows to set the width to avoid user confusion.
        self.funs["irf"] = fitFunction("irf", irf, ["fwhm"], [1], [0], [10], [])

        gauss = "gauss(x, x0, fwhm, A)"
        self.funs["gauss"] = fitFunction(
            "gauss",
            gauss,
            ["x0", "A", "fwhm"],
            [0, 1, 1],
            [-1, 0, 0],
            [1, 10, 10],
            ["x0"],
        )

        dgauss = "dgauss(x, x0, fwhm, A)"
        self.funs["dgauss"] = fitFunction(
            "dgauss",
            dgauss,
            ["x0", "A", "fwhm"],
            [0, 1, 1],
            [-1, 0, 0],
            [1, 10, 10],
            ["x0"],
        )

        d2gauss = "d2gauss(x, x0, fwhm, A)"
        self.funs["d2gauss"] = fitFunction(
            "d2gauss",
            d2gauss,
            ["x0", "A", "fwhm"],
            [0, 1, 1],
            [-1, 0, 0],
            [1, 10, 10],
            ["x0"],
        )

        exp_decay = "ed(x,x0,A,tau)"
        self.funs["exp_decay"] = fitFunction(
            "exp_decay",
            exp_decay,
            ["x0", "A", "tau"],
            [0, 1, 1e3],
            [-1, 1, 1e-8],
            [1, 1, np.inf],
            ["x0"],
        )

        second_order = "so(x, x0, A, k, c0)"
        self.funs["second_order"] = fitFunction(
            "second_order",
            second_order,
            ["x0", "A", "k", "c0"],
            [0, 1, 1e-6, 1],
            [-1, 1, 1e-8, 1],
            [1, 1, 1e-5, 1],
            ["x0"],
        )

        second_order_tau = "so(x, x0, A, 1/tau, c0)"
        self.funs["second_order_tau"] = fitFunction(
            "second_order_tau",
            second_order_tau,
            ["x0", "A", "tau", "c0"],
            [0, 1, 1e-6, 1],
            [-1, 1, 1e-15, 1],
            [1, 1, 1e5, 1],
            ["x0"],
        )

        edcg = "edcg(x,x0,fwhm,A,tau)"
        self.funs["edcg"] = fitFunction(
            "edcg",
            edcg,
            ["x0", "fwhm", "A", "tau"],
            [0, 1e-1, 1, 1e3],
            [-1, 1e-6, 1, 1e-8],
            [1, 1, 1, 1e6],
            ["x0", "fwhm"],
        )


def interp2d(x_new, y_new, x, y, Z):
    # Z has shape (len(y), len(x))
    Zx = np.array([np.interp(x_new, x, row) for row in Z])            # (len(y), len(x_new))
    return np.array([np.interp(y_new, y, col) for col in Zx.T]).T     # (len(y_new), len(x_new))
