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

from pyflakes import (
    api as pyflakes_api,
    messages as pyflakes_messages,
    reporter as pyflakes_reporter,
)

# Flakes messages that name a variable the code uses but does not define.
# `ImportStarUsage` is what Flakes reports in place of `UndefinedName` once the
# code contains a star import (`from module import *`): the name may come from
# that module, or may be missing. Kale cannot look inside the module, so it
# treats such names as missing; they are marshalled only if an ancestor step
# provides them.
_MISSING_NAME_MESSAGES = (
    pyflakes_messages.UndefinedName,
    pyflakes_messages.UndefinedExport,
    pyflakes_messages.ImportStarUsage,
)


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


class MessageReporter(pyflakes_reporter.Reporter):
    """Flakes reporter that keeps the reported messages as objects."""

    def __init__(self, warning_stream, error_stream):
        super().__init__(warning_stream, error_stream)
        self.messages = []

    def flake(self, message):
        """Store a Flakes message instead of printing it."""
        self.messages.append(message)


def pyflakes_report(code):
    """Inspect code using PyFlakes to detect any 'missing name' report.

    Args:
        code: A multiline string representing Python code

    Returns: a set of names that have been reported missing by Flakes
    """
    flakes_stdout = StreamList()
    flakes_stderr = StreamList()
    rep = MessageReporter(flakes_stdout.reset(), flakes_stderr.reset())
    pyflakes_api.check(code, filename="kale", reporter=rep)

    # the stderr stream should be used just for compilation error, so if any
    # message is found in the stderr stream, raise an exception
    if rep._stderr():
        raise RuntimeError(
            "Flakes reported the following error:\n{}".format("\t" + "\t".join(rep._stderr()))
        )

    # Using a `set` to avoid repeating the same var names in case they are
    # reported missing multiple times by flakes. The name is always the first
    # argument of the message; reading it from the message object, instead of
    # from its text, keeps Kale from mistaking other reports for names (e.g.
    # "'from x import *' used; unable to detect undefined names").
    return {
        message.message_args[0]
        for message in rep.messages
        if isinstance(message, _MISSING_NAME_MESSAGES)
    }
