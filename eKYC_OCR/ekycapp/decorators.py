from functools import wraps
from time import perf_counter


def measure_time(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = perf_counter()

        result = func(*args, **kwargs)

        duration_ms = round((perf_counter() - start_time) * 1000,2)
        return result, duration_ms

    return wrapper
