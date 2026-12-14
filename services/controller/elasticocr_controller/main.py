"""Run one OpenStack controller on the Ubuntu host (observe mode by default)."""

from __future__ import annotations

import argparse
import logging
import os
import signal
import threading
from pathlib import Path

from .cloud_provider import OpenStackProvider
from .config import load_config
from .load_balancer import HAProxyRuntime
from .logging import configure_logging
from .metrics_provider import PrometheusMetrics
from .reconciler import Journal, Reconciler

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="ElasticOCR pool reconciler")
    parser.add_argument(
        "--config", type=Path, default=Path("/etc/elasticocr-controller/config.yaml")
    )
    parser.add_argument(
        "--state", type=Path, default=Path("/var/lib/elasticocr-controller/state.json")
    )
    parser.add_argument(
        "--user-data", type=Path, default=Path("/opt/elasticocr-controller/ocr-worker.yaml")
    )
    parser.add_argument("--interval", type=int, default=15)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--check-config", action="store_true")
    args = parser.parse_args()
    configure_logging()
    config = load_config(args.config)
    if args.check_config:
        logger.info("controller config valid", extra={"context": {"mode": config.mode}})
        return
    if args.interval < 1 or not args.user_data.is_file():
        parser.error("interval must be positive and cloud-init worker user-data must exist")
    import fcntl  # Ubuntu-only singleton lock; keep out of Windows contract/unit imports.

    import openstack

    args.state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (args.state.parent / "controller.lock").open("w", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("controller already running for this state directory") from error
        journal = Journal(args.state)
        connection = openstack.connect(cloud=os.environ.get("OS_CLOUD", "elasticocr-controller"))
        cloud = OpenStackProvider(connection, config.pool, args.user_data)
        metrics = PrometheusMetrics(
            str(config.metrics.base_url), config.metrics.query_timeout_seconds
        )
        balancer = HAProxyRuntime(config.load_balancer)
        controller = Reconciler(config, cloud, metrics, balancer, journal)
        stopped = threading.Event()
        if not args.once:
            signal.signal(signal.SIGTERM, lambda *_: stopped.set())
            signal.signal(signal.SIGINT, lambda *_: stopped.set())
        try:
            while not stopped.is_set():
                try:
                    controller.reconcile()
                except Exception as error:
                    logger.error(
                        "reconciliation failed; no new mutation until next inventory cycle",
                        extra={"context": {"error_type": type(error).__name__}},
                    )
                    if args.once:
                        raise
                if args.once:
                    break
                stopped.wait(args.interval)
        finally:
            metrics.close()
            connection.close()
