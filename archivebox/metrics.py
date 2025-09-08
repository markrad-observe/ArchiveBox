"""
OpenTelemetry metrics collection for ArchiveBox.

This module provides comprehensive metrics collection for monitoring:
- HTTP request metrics (latency, throughput, error rates)
- Archive operation metrics (snapshots created, updated, failed)
- System resource metrics (CPU, memory, disk usage)
- Database operation metrics
- Background worker metrics
"""

import time
import psutil
from typing import Optional
from functools import wraps

from opentelemetry.metrics import Meter


class ArchiveBoxMetrics:
    """Centralized metrics collection for ArchiveBox."""
    
    def __init__(self, meter: Optional[Meter] = None):
        self.meter = meter
        if not self.meter:
            try:
                from archivebox.otel import get_meter
                self.meter = get_meter()
            except ImportError:
                self.meter = None
        
        if self.meter:
            self._init_metrics()
    
    def _init_metrics(self):
        """Initialize all metrics instruments."""
        # HTTP Request Metrics
        self.http_requests_total = self.meter.create_counter(
            name="archivebox_http_requests_total",
            description="Total number of HTTP requests",
            unit="1"
        )
        
        self.http_request_duration = self.meter.create_histogram(
            name="archivebox_http_request_duration_seconds",
            description="HTTP request duration in seconds",
            unit="s"
        )
        
        self.http_request_size = self.meter.create_histogram(
            name="archivebox_http_request_size_bytes",
            description="HTTP request size in bytes",
            unit="By"
        )
        
        self.http_response_size = self.meter.create_histogram(
            name="archivebox_http_response_size_bytes",
            description="HTTP response size in bytes",
            unit="By"
        )
        
        # Archive Operation Metrics
        self.snapshots_total = self.meter.create_counter(
            name="archivebox_snapshots_total",
            description="Total number of snapshots processed",
            unit="1"
        )
        
        self.snapshot_duration = self.meter.create_histogram(
            name="archivebox_snapshot_duration_seconds",
            description="Time taken to create a snapshot",
            unit="s"
        )
        
        self.extraction_operations_total = self.meter.create_counter(
            name="archivebox_extraction_operations_total",
            description="Total number of extraction operations",
            unit="1"
        )
        
        self.extraction_duration = self.meter.create_histogram(
            name="archivebox_extraction_duration_seconds",
            description="Time taken for extraction operations",
            unit="s"
        )
        
        # Database Metrics
        self.db_operations_total = self.meter.create_counter(
            name="archivebox_db_operations_total",
            description="Total number of database operations",
            unit="1"
        )
        
        self.db_operation_duration = self.meter.create_histogram(
            name="archivebox_db_operation_duration_seconds",
            description="Database operation duration in seconds",
            unit="s"
        )
        
        # Worker Metrics
        self.worker_tasks_total = self.meter.create_counter(
            name="archivebox_worker_tasks_total",
            description="Total number of worker tasks",
            unit="1"
        )
        
        self.worker_task_duration = self.meter.create_histogram(
            name="archivebox_worker_task_duration_seconds",
            description="Worker task duration in seconds",
            unit="s"
        )
        
        self.active_workers = self.meter.create_up_down_counter(
            name="archivebox_active_workers",
            description="Number of active worker processes",
            unit="1"
        )
        
        # System Resource Metrics
        self.system_cpu_usage = self.meter.create_gauge(
            name="archivebox_system_cpu_usage_percent",
            description="System CPU usage percentage",
            unit="%"
        )
        
        self.system_memory_usage = self.meter.create_gauge(
            name="archivebox_system_memory_usage_bytes",
            description="System memory usage in bytes",
            unit="By"
        )
        
        self.system_disk_usage = self.meter.create_gauge(
            name="archivebox_system_disk_usage_bytes",
            description="System disk usage in bytes",
            unit="By"
        )
        
        # Archive Collection Metrics
        self.archive_size_total = self.meter.create_gauge(
            name="archivebox_archive_size_bytes",
            description="Total size of archive collection in bytes",
            unit="By"
        )
        
        self.snapshots_count = self.meter.create_gauge(
            name="archivebox_snapshots_count",
            description="Total number of snapshots in collection",
            unit="1"
        )
    
    def record_http_request(self, method: str, path: str, status_code: int, 
                           duration: float, request_size: int = 0, response_size: int = 0):
        """Record HTTP request metrics."""
        if not self.meter:
            return
            
        labels = {
            "method": method,
            "path": path,
            "status_code": str(status_code),
            "status_class": f"{status_code // 100}xx"
        }
        
        self.http_requests_total.add(1, labels)
        self.http_request_duration.record(duration, labels)
        
        if request_size > 0:
            self.http_request_size.record(request_size, labels)
        if response_size > 0:
            self.http_response_size.record(response_size, labels)
    
    def record_snapshot_operation(self, operation: str, status: str, duration: float, url: str = ""):
        """Record snapshot operation metrics."""
        if not self.meter:
            return
            
        labels = {
            "operation": operation,
            "status": status,
        }
        
        self.snapshots_total.add(1, labels)
        self.snapshot_duration.record(duration, labels)
    
    def record_extraction_operation(self, extractor: str, status: str, duration: float):
        """Record extraction operation metrics."""
        if not self.meter:
            return
            
        labels = {
            "extractor": extractor,
            "status": status,
        }
        
        self.extraction_operations_total.add(1, labels)
        self.extraction_duration.record(duration, labels)
    
    def record_db_operation(self, operation: str, table: str, duration: float, status: str = "success"):
        """Record database operation metrics."""
        if not self.meter:
            return
            
        labels = {
            "operation": operation,
            "table": table,
            "status": status,
        }
        
        self.db_operations_total.add(1, labels)
        self.db_operation_duration.record(duration, labels)
    
    def record_worker_task(self, task_type: str, status: str, duration: float):
        """Record worker task metrics."""
        if not self.meter:
            return
            
        labels = {
            "task_type": task_type,
            "status": status,
        }
        
        self.worker_tasks_total.add(1, labels)
        self.worker_task_duration.record(duration, labels)
    
    def update_worker_count(self, count: int):
        """Update active worker count."""
        if not self.meter:
            return
        self.active_workers.add(count)
    
    def update_system_metrics(self):
        """Update system resource metrics."""
        if not self.meter:
            return
            
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=None)
            self.system_cpu_usage.set(cpu_percent)
            
            # Memory usage
            memory = psutil.virtual_memory()
            self.system_memory_usage.set(memory.used)
            
            # Disk usage (for the current directory)
            disk = psutil.disk_usage('.')
            self.system_disk_usage.set(disk.used)
            
        except Exception:
            # Don't fail if system metrics collection fails
            pass
    
    def update_archive_metrics(self, total_size: int, snapshot_count: int):
        """Update archive collection metrics."""
        if not self.meter:
            return
            
        self.archive_size_total.set(total_size)
        self.snapshots_count.set(snapshot_count)


# Global metrics instance
_metrics_instance: Optional[ArchiveBoxMetrics] = None


def get_metrics() -> Optional[ArchiveBoxMetrics]:
    """Get the global metrics instance."""
    global _metrics_instance
    if _metrics_instance is None:
        _metrics_instance = ArchiveBoxMetrics()
    return _metrics_instance


def timed_operation(operation_type: str, **labels):
    """Decorator to time operations and record metrics."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            metrics = get_metrics()
            if not metrics:
                return func(*args, **kwargs)
            
            start_time = time.time()
            status = "success"
            
            try:
                result = func(*args, **kwargs)
                return result
            except Exception:
                status = "error"
                raise
            finally:
                duration = time.time() - start_time
                
                # Record metrics based on operation type
                if operation_type == "snapshot":
                    metrics.record_snapshot_operation(
                        operation=labels.get("operation", "unknown"),
                        status=status,
                        duration=duration,
                        url=labels.get("url", "")
                    )
                elif operation_type == "extraction":
                    metrics.record_extraction_operation(
                        extractor=labels.get("extractor", "unknown"),
                        status=status,
                        duration=duration
                    )
                elif operation_type == "db":
                    metrics.record_db_operation(
                        operation=labels.get("operation", "unknown"),
                        table=labels.get("table", "unknown"),
                        duration=duration,
                        status=status
                    )
                elif operation_type == "worker":
                    metrics.record_worker_task(
                        task_type=labels.get("task_type", "unknown"),
                        status=status,
                        duration=duration
                    )
        
        return wrapper
    return decorator
