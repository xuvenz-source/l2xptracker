"""Invocation-local memo for deterministic pixel comparisons.

Only completed results (including abstention) are retained. Exceptions are
retryable and no OCR output, vote, or cross-capture state is cached.
"""
def result_reader(build):
    ready=False
    value=None
    def read():
        nonlocal ready,value
        if not ready:
            value=build()
            ready=True
        return value
    return read
