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

import * as React from 'react';
import { createRoot, Root } from 'react-dom/client';
import Commands from '../../lib/Commands';
import { IDeploymentState, useDeployment } from './useDeployment';

jest.mock('../../lib/Commands');

const { act } = React;
const MockCommands = Commands as jest.MockedClass<typeof Commands>;

describe('useDeployment run polling', () => {
  let root: Root;
  let deployment: IDeploymentState;
  let stopPolling: jest.Mock;

  const TestPanel = () => {
    deployment = useDeployment({
      tracker: {
        currentWidget: { context: { path: 'nb.ipynb' }, model: null },
      } as any,
      kernel: {} as any,
      docManager: {} as any,
      autoSaveOnCompileOrRun: true,
      outputPath: '',
      resolvedDefaultBaseImage: '',
    });
    return null;
  };

  beforeEach(async () => {
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
    stopPolling = jest.fn();
    MockCommands.mockImplementation(
      () =>
        ({
          validateMetadata: async () => true,
          compilePipeline: async () => ({ success: true }),
          uploadPipeline: async () => ({
            pipeline: { pipelineid: 'p', versionid: 'v', name: 'n' },
          }),
          runPipeline: async () => ({ id: 'run-1', name: 'n', status: null }),
          pollRun: () => stopPolling,
        }) as any,
    );
    root = createRoot(document.createElement('div'));
    await act(async () => root.render(<TestPanel />));
    await act(async () => deployment.triggerRun());
  });

  afterEach(async () => {
    await act(async () => root.unmount());
  });

  it('keeps polling after the run is submitted', () => {
    expect(deployment.runDeployment).toBe(false);
    expect(stopPolling).not.toHaveBeenCalled();
  });

  it('stops when the progress panel is closed', async () => {
    await act(async () => deployment.onPanelRemove());
    expect(stopPolling).toHaveBeenCalledTimes(1);
    expect(deployment.deployProgress).toBeNull();
  });

  it('stops when another deployment starts', async () => {
    await act(async () => deployment.triggerCompile());
    expect(stopPolling).toHaveBeenCalledTimes(1);
  });

  it('stops when the panel is unmounted', async () => {
    await act(async () => root.unmount());
    expect(stopPolling).toHaveBeenCalledTimes(1);
  });
});
