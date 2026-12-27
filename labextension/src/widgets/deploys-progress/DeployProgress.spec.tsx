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
import { renderToStaticMarkup } from 'react-dom/server';
import { DeployProgress } from './DeployProgress';

describe('DeployProgress run status', () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  it.each([
    [null, 'Run submitted to KFP'],
    ['RUNTIME_STATE_UNSPECIFIED', 'Run submitted to KFP'],
    ['PENDING', 'Run submitted to KFP'],
    ['RUNNING', 'Run submitted to KFP'],
    ['PAUSED', 'Run submitted to KFP'],
    ['CANCELING', 'Canceling'],
    ['CANCELED', 'Canceled'],
    ['FAILED', 'Failed'],
    ['SKIPPED', 'Skipped'],
    ['SUCCEEDED', 'Done'],
  ])('shows a run that is %s as "%s"', (status, text) => {
    const consoleError = jest.spyOn(console, 'error').mockImplementation();
    const container = document.createElement('div');
    container.innerHTML = renderToStaticMarkup(
      <DeployProgress
        showRunProgress={true}
        runPipeline={{ id: 'run-1', name: 'run', status }}
      />,
    );
    expect(container.querySelector('a')?.textContent).toBe(text);
    expect(consoleError).not.toHaveBeenCalled();
  });
});
