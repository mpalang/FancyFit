# -*- coding: utf-8 -*-
"""
Created on Mon Jul 20 13:57:37 2026

@author: moritzpalang
"""
import traceback

from PySide6.QtCore import QObject, Signal, Slot

from fittoolkit import GlobalFit


class GlobalFitWorker(QObject):
    error = Signal(tuple)
    progress = Signal(object)
    result = Signal(object)
    finished = Signal()

    def __init__(self, data, funs, parms, bounds, settings):
        super().__init__()
        self.x = data.x
        self.y = data.y
        self.z = data.z.T
        self.funs = funs
        self.parms = parms
        self.bounds = bounds
        self.settings = settings
        self.fast_fit, x_points, y_points = self.settings.pop("fast_fit", [False, None, None])
        if self.fast_fit:
            self.reduce_data(int(x_points), int(y_points))

    def reduce_data(self, x_points: int, y_points: int):
        if x_points < len(self.x):
            step = len(self.x) // x_points
            self.x = self.x[::step]
            self.z = self.z[:, ::step]

        if y_points < len(self.y):
            step = len(self.y) // y_points
            self.y = self.y[::step]
            self.z = self.z[::step, :]

    @Slot()
    def run(self):
        try:
            result = GlobalFit(
                self.x,
                self.y,
                self.z,
                self.funs,
                self.parms,
                self.bounds,
                settings=self.settings,
                callback=self.progress.emit,
            )
            self.result.emit(result)
        except Exception as e:
            error_msg = str(traceback.format_exc())
            self.error.emit((e, error_msg))
        finally:
            self.finished.emit()
