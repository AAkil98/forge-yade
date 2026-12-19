# SPDX-License-Identifier: MIT
"""What the container runs: `python3 -P -m forge_yade <arguments>` (decision 0007)."""

import sys

from forge_yade.cli import main

sys.exit(main())
