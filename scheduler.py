from asyncio import current_task
import time
from dataclasses import dataclass, field
from typing import Callable
import heapq

# Note: Tasks are first compared by 'next_time' for scheduling, then by 'priority' to break ties.
@dataclass(order=True) 
class CooperativeTask:
    # The period of the task in seconds, used to calculate the next run time.
    period: float = field(compare=False) 
    # The function to call when the task runs.
    callback: Callable = field(compare=False) 
    # Unique indentifier for the task. Used for debugging and monitoring. Not used for scheduling comparison.
    task_id: int = field(compare=False)
    # The next time the task should run, used for scheduling. Prioritize comparison based on this field.
    next_time: float = field(default=0.0) 
    # The priority of the task to distinguish tasks with the same 'next_time'. Lower values indicate higher priority (heapq defaults as min-heap).
    priority: int = field(default=0) 
    # The phase offset of the task in seconds, used to stagger task execution. To balance execution load.
    phase: float = field(default=0.0, compare=False) 
    # The last time the task was run.
    last_run: float = field(default=0.0, compare=False)
    # The last duration of the task, used for monitoring performance.
    last_duration: float = field(default=0.0, compare=False)
    # The maximum duration of the task, used for monitoring performance.
    max_duration: float = field(default=0.0, compare=False)


class CooperativeScheduler:

    def __init__(self, allow_busy_wait=False):
        # If True, the scheduler will use busy-waiting instead of sleeping to achieve more precise timing at the cost of higher CPU usage.
        self._allow_busy_wait = allow_busy_wait
        # List of tasks to be scheduled. This will be converted into a priority queue (min-heap) for efficient scheduling based on next run time and priority.
        self._tasks = [] 
        # Flag to indicate if the scheduler is running.
        self._running = False
        # Dictionary to store task metrics for monitoring and debugging.
        self._task_metrics = {} 

    def task(self, frequency_hz: float, phase: float = 0.0, priority: int = 0):
        def decorator(func):
            task_period = 1.0 / frequency_hz
            task = CooperativeTask(
                period=task_period,
                callback=func,
                task_id=len(self._tasks),
                priority=priority,
                phase=phase,
            )

            self._tasks.append(task)

            return func
        return decorator

    def run(self):
        epoch = time.perf_counter()

        # Initialize the scheduler's priority queue with added tasks.        
        heap = []
        for task in self._tasks:
            task.next_time = epoch + task.phase
            heapq.heappush(heap, task)

        # Main Loop for task scheduling and execution.
        self._running = True
        while self._running:
            # Peek at the next task to run without removing it from the heap.
            next_task = heap[0]
            now = time.perf_counter()
            remaining = next_task.next_time - now

            # If there is time remaining until the next task should run, then sleep for that duration.
            if remaining > 0:
                self._sleep(remaining)

            # If we get to here the task is ready to run.
            current_task = heapq.heappop(heap)
            task_start = time.perf_counter()
            dt = task_start - current_task.last_run
            try:
                current_task.callback(dt, current_task) # Run the task
            except Exception as e:
                print(f"Task {current_task.callback.__name__} failed: {e}")

            # Check for execution time error.
            end_time = time.perf_counter()
            task_duration = end_time - task_start
            if task_duration > current_task.period: # Todo: Consider adding a deadline based on the context of all tasks and phases.
                print(
                    f"[ERROR] Task '{current_task.callback.__name__}' "
                    f"missed deadline. Runtime={task_duration*1000:.2f}ms "
                    f"Period={current_task.period*1000:.2f}ms"
                )

            # Update task's monitoring metrics. and set the next run time.
            current_task.last_run = task_start
            current_task.last_duration = task_duration
            current_task.max_duration = max(current_task.max_duration, task_duration)

            # Set the next run time. Make sure it's a time in the future to avoid scheduling tasks in the past if they overrun.
            while current_task.next_time <= end_time:
                current_task.next_time += current_task.period

            heapq.heappush(heap, current_task)

            # Update the task metrics dictionary for monitoring and debugging purposes.
            self._task_metrics[current_task.task_id] = {
                " schedule_accuracy (%)": (dt / current_task.period * 100).__round__(2),
                "running_frequency (Hz)": (1/dt).__round__(2), 
            }
    
    def _sleep(self, duration):
        if self._allow_busy_wait:
            # Busy-waiting loop for more precise timing at the cost of higher CPU usage.
            end_time = time.perf_counter() + duration
            while time.perf_counter() < end_time:
                pass
        else:
            time.sleep(duration) # Use system sleep to avoid busy-waiting.

    def print_metrics(self):
        for task_id, metrics in self._task_metrics.items():
            print(f"Task ID: {task_id}, Metrics: {metrics}")

    def stop(self):
        self._running = False