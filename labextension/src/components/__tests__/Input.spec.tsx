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

import React from 'react';
import { act } from 'react';
import { createRoot, Root } from 'react-dom/client';

import { Input } from '../Input';

// Callers such as the pipeline name field decide what to do with an invalid
// value (LeftPanel disables Compile and Run). Input must keep passing every
// value on, or the caller is left holding the last valid one.
describe('Input', () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeAll(() => {
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
  });

  beforeEach(() => {
    container = document.createElement('div');
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  const type = (value: string) => {
    const input = container.querySelector('input') as HTMLInputElement;
    const setValue = Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      'value',
    )!.set!;
    act(() => {
      setValue.call(input, value);
      input.dispatchEvent(new Event('input', { bubbles: true }));
    });
  };

  it('passes a value that fails the regex on to the caller', () => {
    const updateValue = jest.fn();
    act(() =>
      root.render(
        <Input
          value="my-pipeline"
          regex="^[a-z]([-a-z0-9]*[a-z0-9])?$"
          regexErrorMsg="Invalid name"
          updateValue={updateValue}
        />,
      ),
    );

    type('my-pipeline-');

    expect(updateValue).toHaveBeenCalledWith('my-pipeline-', 0);
  });
});
