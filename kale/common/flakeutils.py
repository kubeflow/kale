# Copyright 2026 The Kubeflow Authors.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import re

from pyflakes import api as pyflakes_api, reporter as pyflakes_reporter


class StreamList:
    """Simulate a file object to store Flakes' report streams."""

    def __init__(self):
        self.out = []

    def write(self, text):
        """Write to stream list."""
        self.out.append(text)

    def reset(self):
        """Clean the stream list."""
        self.out = []
        return self

    def __call__(self):
        """Return the stream list."""
        return self.out


def pyflakes_report(code, shadowed_builtins=()):
    """Inspect code using PyFlakes to detect any 'missing name' report.

    Args:
        code: A multiline string representing Python code
        shadowed_builtins: Names of builtins to report like any other name,
            because the code expects a variable of that name instead

    Returns: a list of names that have been reported missing by Flakes
    """
    if shadowed_builtins:
        # PyFlakes never reports a builtin, unless it is deleted first
        code = f"del {', '.join(sorted(shadowed_builtins))}\n{code}"
    flakes_stdout = StreamList()
    flakes_stderr = StreamList()
    rep = pyflakes_reporter.Reporter(flakes_stdout.reset(), flakes_stderr.reset())
    pyflakes_api.check(code, filename="kale", reporter=rep)

    # the stderr stream should be used just for compilation error, so if any
    # message is found in the stderr stream, raise an exception
    if rep._stderr():
        raise RuntimeError(
            "Flakes reported the following error:\n{}".format("\t" + "\t".join(rep._stderr()))
        )

    # Match names
    p = r"'(.+?)'"

    out = rep._stdout()
    # Using a `set` to avoid repeating the same var names in case they are
    # reported missing multiple times by flakes
    undef_vars = set()
    # iterate over all the flakes report output, keeping only lines
    # with 'undefined name' reports
    for line in filter(lambda a: a != "\n" and "undefined name" in a, out):
        var_search = re.search(p, line)
        undef_vars.add(var_search.group(1))
    return undef_vars
