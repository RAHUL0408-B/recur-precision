import errno
import os
import sys

from .cli import main

try:
    code = main()
    sys.stdout.flush()
except OSError as exc:
    # The reader closed the pipe (`python -m recur ... | head`). Linux raises
    # BrokenPipeError (EPIPE); Windows raises EINVAL. Stop quietly, no traceback.
    if exc.errno not in (errno.EPIPE, errno.EINVAL):
        raise
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    code = 0
except KeyboardInterrupt:
    code = 130
sys.exit(code)
