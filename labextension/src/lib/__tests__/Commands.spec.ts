// Copyright 2026 The Kubeflow Authors.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
// http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

import Commands from '../Commands';
import { _legacy_executeRpcAndShowRPCError } from '../RPCUtils';

jest.mock('../RPCUtils', () => ({
  ...jest.requireActual('../RPCUtils'),
  _legacy_executeRpcAndShowRPCError: jest.fn(),
}));

const getRun = _legacy_executeRpcAndShowRPCError as jest.Mock;

const run = (status: string | null) => ({ id: 'run-1', name: 'run', status });

describe('Commands.pollRun', () => {
  const commands = new Commands({} as any, {} as any);

  beforeEach(() => {
    jest.useFakeTimers();
    getRun.mockReset();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  const poll = (statuses: (string | null)[]) => {
    statuses.forEach(status => getRun.mockResolvedValueOnce(run(status)));
    const onUpdate = jest.fn();
    const stop = commands.pollRun(run(null), onUpdate);
    const seen = () => onUpdate.mock.calls.map(([x]) => x.runPipeline.status);
    return { onUpdate, seen, stop };
  };

  it.each(['SUCCEEDED', 'FAILED', 'CANCELED', 'SKIPPED'])(
    'follows a run until it is %s',
    async finalStatus => {
      const statuses = [
        null,
        'RUNTIME_STATE_UNSPECIFIED',
        'PENDING',
        'RUNNING',
        'PAUSED',
        'CANCELING',
        finalStatus,
      ];
      const { seen } = poll(statuses);
      await jest.advanceTimersByTimeAsync(60000);
      expect(seen()).toEqual(statuses);
      expect(getRun).toHaveBeenCalledTimes(statuses.length);
    },
  );

  it('keeps the last status and stops when the run cannot be fetched', async () => {
    const { seen } = poll(['RUNNING']);
    getRun.mockResolvedValueOnce(null);
    await jest.advanceTimersByTimeAsync(60000);
    expect(seen()).toEqual(['RUNNING']);
    expect(getRun).toHaveBeenCalledTimes(2);
  });

  it('makes no more requests once stopped', async () => {
    const { seen, stop } = poll(['RUNNING', 'SUCCEEDED']);
    await jest.advanceTimersByTimeAsync(0);
    stop();
    await jest.advanceTimersByTimeAsync(60000);
    expect(seen()).toEqual(['RUNNING']);
    expect(getRun).toHaveBeenCalledTimes(1);
  });

  it('ignores a response that arrives after it is stopped', async () => {
    const { onUpdate, stop } = poll(['RUNNING']);
    stop();
    await jest.advanceTimersByTimeAsync(60000);
    expect(onUpdate).not.toHaveBeenCalled();
    expect(getRun).toHaveBeenCalledTimes(1);
  });
});
