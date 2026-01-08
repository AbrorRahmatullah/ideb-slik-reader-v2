"""
Task Manager service for SLIK Reader application.

Manages:
- Task queue and registration
- Progress tracking
- Task lifecycle (active → completed/error)
- Cleanup of old tasks
"""

import time
import threading
import queue
from typing import Optional, Dict, Set
from collections import defaultdict
from datetime import datetime


class TaskRegistry:
    """Thread-safe registry for tracking task metadata"""

    def __init__(self):
        """Initialize task registry"""
        self._registry = {}
        self._lock = threading.RLock()

    def register_task(self, task_id: str, username: str, filename: str) -> Dict:
        """
        Register a new task.

        Args:
            task_id: Unique task identifier
            username: Username who started task
            filename: Name of file being processed

        Returns:
            Task info dictionary
        """
        with self._lock:
            task_info = {
                'created_at': time.time(),
                'username': username,
                'filename': filename,
                'status': 'active',
                'upload_session': int(time.time() * 1000)
            }
            self._registry[task_id] = task_info
            return task_info

    def get_task(self, task_id: str) -> Optional[Dict]:
        """Get task info"""
        with self._lock:
            return self._registry.get(task_id)

    def is_active(self, task_id: str) -> bool:
        """Check if task is active"""
        with self._lock:
            if task_id not in self._registry:
                return False
            return self._registry[task_id]['status'] == 'active'

    def mark_completed(self, task_id: str) -> None:
        """Mark task as completed"""
        with self._lock:
            if task_id in self._registry:
                self._registry[task_id]['status'] = 'completed'
                self._registry[task_id]['completed_at'] = time.time()

    def mark_error(self, task_id: str) -> None:
        """Mark task as errored"""
        with self._lock:
            if task_id in self._registry:
                self._registry[task_id]['status'] = 'error'
                self._registry[task_id]['error_at'] = time.time()

    def get_user_active_tasks(self, username: str) -> Set[str]:
        """Get all active tasks for a user"""
        with self._lock:
            return {
                task_id for task_id, info in self._registry.items()
                if info['username'] == username and info['status'] == 'active'
            }

    def cleanup_old_tasks(self, max_age_seconds: int = 7200) -> int:
        """
        Remove old completed/error tasks from registry.

        Args:
            max_age_seconds: Age threshold for cleanup (default: 2 hours)

        Returns:
            Number of tasks removed
        """
        with self._lock:
            current_time = time.time()
            tasks_to_remove = []

            for task_id, info in self._registry.items():
                if info['status'] in ['completed', 'error']:
                    completion_time = info.get('completed_at') or info.get('error_at', current_time)
                    if current_time - completion_time > max_age_seconds:
                        tasks_to_remove.append(task_id)

            for task_id in tasks_to_remove:
                del self._registry[task_id]

            return len(tasks_to_remove)

    def get_all_tasks(self) -> Dict:
        """Get copy of all tasks"""
        with self._lock:
            return self._registry.copy()

    def count_by_status(self) -> Dict[str, int]:
        """Count tasks by status"""
        with self._lock:
            counts = defaultdict(int)
            for info in self._registry.values():
                counts[info['status']] += 1
            return dict(counts)


class ProgressTracker:
    """Thread-safe progress tracking for tasks"""

    def __init__(self):
        """Initialize progress tracker"""
        self._progress = {}
        self._lock = threading.RLock()

    def create_progress(self, task_id: str) -> Dict:
        """
        Create progress entry for task.

        Args:
            task_id: Task identifier

        Returns:
            Progress info dictionary
        """
        with self._lock:
            progress_info = {
                'progress': 0,
                'status': 'processing',
                'message': '',
                'timestamp': time.time(),
                'created_at': time.time(),
                'progress_bars': {'file_processing': 0, 'db_processing': 0},
                'temp_metadata': {}
            }
            self._progress[task_id] = progress_info
            return progress_info

    def get_progress(self, task_id: str) -> Optional[Dict]:
        """Get progress info for task"""
        with self._lock:
            return self._progress.get(task_id)

    def update_progress(
        self,
        task_id: str,
        progress: int,
        status: str = 'processing',
        message: str = None,
        metadata: Dict = None
    ) -> bool:
        """
        Update task progress.

        Args:
            task_id: Task identifier
            progress: Progress percentage (0-100)
            status: Task status
            message: Status message
            metadata: Additional metadata

        Returns:
            True if successful, False if task not found
        """
        with self._lock:
            if task_id not in self._progress:
                return False

            self._progress[task_id]['progress'] = int(min(progress, 100))
            self._progress[task_id]['status'] = status
            self._progress[task_id]['timestamp'] = time.time()
            self._progress[task_id]['last_update'] = datetime.now().isoformat()

            if message:
                self._progress[task_id]['message'] = message

            if metadata:
                self._progress[task_id]['temp_metadata'] = metadata

            # Update progress bars
            self._progress[task_id]['progress_bars']['file_processing'] = min(progress, 80)
            self._progress[task_id]['progress_bars']['db_processing'] = max(0, progress - 80)

            return True

    def get_snapshot(self, task_ids: list = None) -> Dict:
        """
        Get snapshot of progress for multiple tasks.

        Args:
            task_ids: List of task IDs (None for all)

        Returns:
            Dictionary of task_id → progress info
        """
        with self._lock:
            if task_ids is None:
                return {tid: info.copy() for tid, info in self._progress.items()}
            return {tid: self._progress.get(tid) for tid in task_ids if tid in self._progress}

    def remove_progress(self, task_id: str) -> bool:
        """Remove progress entry for task"""
        with self._lock:
            if task_id in self._progress:
                del self._progress[task_id]
                return True
            return False

    def cleanup_old_progress(self, max_age_seconds: int = 300) -> int:
        """
        Remove old completed progress entries.

        Args:
            max_age_seconds: Age threshold for cleanup (default: 5 minutes)

        Returns:
            Number of entries removed
        """
        with self._lock:
            current_time = time.time()
            tasks_to_remove = []

            for task_id, info in self._progress.items():
                if info['status'] in ['completed', 'error']:
                    if current_time - info.get('timestamp', current_time) > max_age_seconds:
                        tasks_to_remove.append(task_id)

            for task_id in tasks_to_remove:
                del self._progress[task_id]

            return len(tasks_to_remove)


class TaskManager:
    """
    Central task management system.

    Combines registry and progress tracking with queue management.
    """

    def __init__(self, queue_size: int = 1000):
        """
        Initialize TaskManager.

        Args:
            queue_size: Maximum queue size
        """
        self.queue = queue.Queue(maxsize=queue_size)
        self.registry = TaskRegistry()
        self.progress = ProgressTracker()
        self.results = {}
        self._results_lock = threading.RLock()

    def create_task(self, task_id: str, username: str, filename: str) -> str:
        """
        Create and register a new task.

        Args:
            task_id: Unique task ID
            username: Username
            filename: Filename

        Returns:
            Task ID
        """
        self.registry.register_task(task_id, username, filename)
        self.progress.create_progress(task_id)
        return task_id

    def queue_task(self, task_id: str, files: list, user_info: dict) -> bool:
        """
        Queue task for processing.

        Args:
            task_id: Task ID
            files: File data
            user_info: User information

        Returns:
            True if queued successfully
        """
        try:
            self.queue.put_nowait((task_id, files, user_info))
            return True
        except queue.Full:
            return False

    def mark_result(self, task_id: str, result: dict) -> None:
        """Store result for completed task"""
        with self._results_lock:
            self.results[task_id] = result

    def get_result(self, task_id: str) -> Optional[dict]:
        """Get result for task"""
        with self._results_lock:
            return self.results.get(task_id)

    def cleanup(self) -> Dict[str, int]:
        """
        Perform full cleanup of old tasks.

        Returns:
            Dictionary with cleanup statistics
        """
        removed_registry = self.registry.cleanup_old_tasks()
        removed_progress = self.progress.cleanup_old_progress()

        return {
            'registry_removed': removed_registry,
            'progress_removed': removed_progress,
            'total_removed': removed_registry + removed_progress
        }

    def get_stats(self) -> Dict:
        """Get system statistics"""
        return {
            'queue_size': self.queue.qsize(),
            'task_counts': self.registry.count_by_status(),
            'progress_count': len(self.progress._progress),
            'results_count': len(self.results)
        }
