from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QObject, QThread, Signal


class WorkerSignals(QObject):
    success = Signal(object)
    error = Signal(object)
    finished = Signal()


class AsyncWorker(QThread):
    """QThread que executa um callable e emite sinais success/error/finished."""

    def __init__(self, worker: Callable[[], Any], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._worker = worker
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            result = self._worker()
        except BaseException as exc:  # noqa: BLE001 — capturar tudo, repassar pelo signal
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            self.signals.error.emit(exc)
            self.signals.finished.emit()
            return
        self.signals.success.emit(result)
        self.signals.finished.emit()


def run_async(
    worker: Callable[[], Any],
    *,
    on_success: Callable[[Any], None] | None = None,
    on_error: Callable[[BaseException], None] | None = None,
    on_finished: Callable[[], None] | None = None,
    parent: QObject | None = None,
) -> AsyncWorker:
    thread = AsyncWorker(worker, parent=parent)
    if on_success is not None:
        thread.signals.success.connect(on_success)
    if on_error is not None:
        thread.signals.error.connect(on_error)
    if on_finished is not None:
        thread.signals.finished.connect(on_finished)
    thread.start()
    return thread
