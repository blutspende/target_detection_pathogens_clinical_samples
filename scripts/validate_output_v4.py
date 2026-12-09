import sys
from guard_v4 import check_write
for path in sys.argv[1:]: check_write(path)
