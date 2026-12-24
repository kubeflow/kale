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

import { STEP_NAME_ERROR_MSG, STEP_NAME_PATTERN } from '../constants';

// https://github.com/kubeflow/kale/issues/882: a hyphenated step name is
// rejected, so the message has to say why pipeline names allow hyphens and
// step names do not.
describe('step name validation', () => {
  const isValidStepName = (name: string) =>
    new RegExp(STEP_NAME_PATTERN).test(name);

  it('accepts names that are valid Python identifiers', () => {
    expect(isValidStepName('add_strings')).toBe(true);
    expect(isValidStepName('_load2')).toBe(true);
  });

  it('rejects hyphenated names', () => {
    expect(isValidStepName('add-strings')).toBe(false);
  });

  it('explains why hyphens are not allowed', () => {
    expect(STEP_NAME_ERROR_MSG).toMatch(/hyphens are not allowed/);
    expect(STEP_NAME_ERROR_MSG).toMatch(/Python identifiers/);
  });
});
