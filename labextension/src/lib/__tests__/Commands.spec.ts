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

describe('Commands.checkRun', () => {
  const commands = new Commands({} as any, {} as any);

  beforeEach(() => {
    jest.useFakeTimers();
    getRun.mockReset();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it.each([null, 'PENDING', 'RUNNING', 'FAILED', 'SUCCEEDED'])(
    'asks for the status once when the run is %s',
    async status => {
      getRun.mockResolvedValue(run(status));
      const onUpdate = jest.fn();
      commands.checkRun(run(null), onUpdate);
      await jest.advanceTimersByTimeAsync(60000);
      expect(onUpdate.mock.calls).toEqual([[{ runPipeline: run(status) }]]);
      expect(getRun).toHaveBeenCalledTimes(1);
    },
  );

  it('keeps the submitted run when the status cannot be fetched', async () => {
    getRun.mockResolvedValue(null);
    const onUpdate = jest.fn();
    commands.checkRun(run(null), onUpdate);
    await jest.advanceTimersByTimeAsync(60000);
    expect(onUpdate).not.toHaveBeenCalled();
  });
});
