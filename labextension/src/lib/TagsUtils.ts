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

import { Notebook, NotebookPanel } from '@jupyterlab/notebook';
import CellUtils from './CellUtils';
import { RESERVED_CELL_NAMES } from '../widgets/cell-metadata/CellMetadataEditor';
import { KALE_TAG_PREFIXES } from '../widgets/cell-metadata/constants';
import {
  CELL_TAG_PREFIXES,
  NOTEBOOK_PATH_KEY,
  RESERVED_CELL_NAME,
  TAG_DISABLED_VALUE,
  TAG_ENABLED_VALUE,
  TAG_SEPARATOR,
} from './sharedConstants';

const STEP_TAG = CELL_TAG_PREFIXES.step;
const PREV_TAG = CELL_TAG_PREFIXES.prev;
const LIMIT_TAG = CELL_TAG_PREFIXES.limit;
const SECRET_TAG = CELL_TAG_PREFIXES.secret;
const IMAGE_TAG = CELL_TAG_PREFIXES.image;
const CACHE_TAG = CELL_TAG_PREFIXES.cache;
const REPORT_TAG = CELL_TAG_PREFIXES.report;
const NOTEBOOK_PREFIX = CELL_TAG_PREFIXES.notebook;

export interface ISecretRef {
  secretName: string;
  secretKey: string;
}

interface IKaleCellTags {
  stepName: string;
  prevStepNames: string[];
  limits?: { [id: string]: string };
  secrets?: { [envName: string]: ISecretRef };
  baseImage?: string;
  enableCaching?: boolean;
  // set when the cell is a `notebook:` reference (stepName = 'notebook:<name>')
  notebookPath?: string;
  generateHtmlReport?: boolean;
}

/** Contains utility functions for manipulating/handling Kale cell tags. */
export default class TagsUtils {
  /**
   * Get all the `step:<name>` tags in the notebook.
   * @param notebook Notebook object
   * @returns Array<str> - a list of the pipeline step names
   */
  public static getAllSteps(notebook: Notebook, cellIndex: number = -1): string[] {
    if (!notebook.model) {
      return [];
    }
    const steps = new Set<string>();
    const toCell = cellIndex < 0 ? notebook.model.cells.length : cellIndex;
    // iterate through the notebook cells
    for (const idx of Array(toCell).keys()) {
      // get the tags of the current cell
      const mt = this.getKaleCellTags(notebook, idx);
      if (
        mt &&
        mt.stepName &&
        mt.stepName !== '' &&
        // notebook references are not steps: they cannot be `prev:` targets
        !mt.stepName.startsWith(NOTEBOOK_PREFIX)
      ) {
        steps.add(mt.stepName);
      }
    }
    return Array.from(steps);
  }

  /**
   * Given a notebook cell index, get the closest previous cell that has a Kale
   * tag
   * @param notebook The notebook object
   * @param current The index of the cell to start the search from
   * @returns string - Name of the `step` tag of the closest previous cell
   */
  public static getPreviousStep(notebook: Notebook, current: number): string | undefined {
    for (let i = current - 1; i >= 0; i--) {
      const mt = this.getKaleCellTags(notebook, i);
      // a `notebook:` reference breaks the merge chain: untagged cells after it
      // belong to the NEXT step, never to a step above the reference
      if (mt && mt.stepName.startsWith(NOTEBOOK_PREFIX)) {
        return undefined;
      }
      if (
        mt &&
        mt.stepName &&
        mt.stepName !== RESERVED_CELL_NAME.skip &&
        mt.stepName !== ''
      ) {
        return mt.stepName;
      }
    }
    return undefined;
  }

  /**
   * Parse a notebook cell's metadata and return all the Kale tags
   * @param notebook Notebook object
   * @param index The index of the notebook cell
   * @returns IKaleCellTags: an object containing all the cell's Kale tags
   */
  public static getKaleCellTags(
    notebook: Notebook,
    index: number,
  ): IKaleCellTags | null {
    const tags: string[] = CellUtils.getCellMetaData(notebook, index, 'tags') || [];
    if (tags) {
      const b_name = tags.map(v => {
        if (RESERVED_CELL_NAMES.includes(v)) {
          return v;
        }
        // a `notebook:<name>` reference is kept whole, so that the cell type
        // can be told apart from a step by its prefix
        if (v.startsWith(NOTEBOOK_PREFIX)) {
          return v;
        }
        if (v.startsWith(STEP_TAG)) {
          return v.replace(STEP_TAG, '');
        }
      }).filter(v => v !== undefined);

      const prevs = tags
        .filter(v => {
          return v.startsWith(PREV_TAG);
        })
        .map(v => {
          return v.replace(PREV_TAG, '');
        });

      const limits: { [id: string]: string } = {};
      tags
        .filter(v => v.startsWith(LIMIT_TAG))
        .map(lim => {
          const values = lim.split(TAG_SEPARATOR);
          // get the limit key and value
          if (values[1] && values[2]) {
            limits[values[1]] = values[2];
          }
        });

      const secrets: { [envName: string]: ISecretRef } = {};
      tags
        .filter(v => v.startsWith(SECRET_TAG))
        .map(s => {
          const values = s.split(TAG_SEPARATOR);
          // secret:<secretName>:<secretKey>:<envName>
          secrets[values[3]] = { secretName: values[1], secretKey: values[2] };
        });

      // Parse base image tag
      let baseImage: string | undefined;
      const imageTag = tags.find(v => v.startsWith(IMAGE_TAG));
      if (imageTag) {
        // Remove the `image:` prefix to get the full image string
        baseImage = imageTag.substring(IMAGE_TAG.length);
      }

      // Parse cache tag
      let enableCaching: boolean | undefined;
      const cacheTag = tags.find(v => v.startsWith(CACHE_TAG));
      if (cacheTag) {
        const cacheValue = cacheTag.substring(CACHE_TAG.length);
        enableCaching = cacheValue === TAG_ENABLED_VALUE ? true : false;
      }

      // Parse report tag
      let generateHtmlReport: boolean | undefined;
      const reportTag = tags.find(v => v.startsWith(REPORT_TAG));
      if (reportTag) {
        const reportValue = reportTag.substring(REPORT_TAG.length);
        generateHtmlReport = reportValue === TAG_ENABLED_VALUE ? true : false;
      }

      const stepName = b_name[0] || '';
      let notebookPath: string | undefined;
      if (stepName.startsWith(NOTEBOOK_PREFIX)) {
        notebookPath =
          (CellUtils.getCellMetaData(
            notebook,
            index,
            NOTEBOOK_PATH_KEY,
          ) as unknown as string) || undefined;
      }

      return {
        stepName: stepName,
        prevStepNames: prevs,
        limits: limits,
        secrets: secrets,
        baseImage: baseImage,
        enableCaching: enableCaching,
        notebookPath: notebookPath,
        generateHtmlReport: generateHtmlReport,
      };
    }
    return null;
  }

  /**
   * Set the provided Kale metadata into the specified notebook cell.
   *
   * This works in two phases:
   * 1. For a notebook reference, store the referenced notebook's path in the
   *    cell metadata (`notebook_path`).
   * 2. Rebuild the cell's Kale tags from `metadata` and write them to the
   *    cell's `tags`.
   *
   * Tags the Kale editor does not manage (e.g. `annotation:`, `label:` or
   * tags from other tools) are kept on the cell.
   * @param notebookPanel NotebookPanel object
   * @param index index of the target cell
   * @param metadata Kale metadata
   */
  public static setKaleCellTags(
    notebookPanel: NotebookPanel,
    index: number,
    metadata: IKaleCellTags
  ): Promise<any> {
    // Phase 1: a notebook reference carries its target's path in the cell
    // metadata (`notebook_path`), which the backend resolves relative to this
    // notebook.
    if (metadata.stepName.startsWith(NOTEBOOK_PREFIX)) {
      if (metadata.notebookPath !== undefined) {
        CellUtils.setCellMetaData(
          notebookPanel,
          index,
          NOTEBOOK_PATH_KEY,
          metadata.notebookPath,
        );
      }
    } else {
      // The cell is no longer a reference, so the path it pointed at is stale.
      // Drop it here, where the tags are rewritten, so the two cannot disagree
      // about whether this cell still references a notebook.
      CellUtils.deleteCellMetaData(notebookPanel, index, NOTEBOOK_PATH_KEY);
    }

    // Phase 2: rebuild the Kale tags and write them to the cell.
    let nb = metadata.stepName;
    // not a reserved name or a notebook reference (written as-is)
    if (
      !RESERVED_CELL_NAMES.includes(metadata.stepName) &&
      !metadata.stepName.startsWith(NOTEBOOK_PREFIX)
    ) {
      nb = STEP_TAG + nb;
    }
    const stepDependencies = metadata.prevStepNames || [];
    const limits = metadata.limits || {};
    const secrets = metadata.secrets || {};
    const baseImage = metadata.baseImage;
    const tags = [nb]
      .concat(stepDependencies.map(v => PREV_TAG + v))
      .concat(
        Object.keys(limits)
          .filter(lim => limits[lim] && String(limits[lim]).trim() !== '')
          .map(lim => LIMIT_TAG + lim + TAG_SEPARATOR + limits[lim]),
      )
      .concat(
        Object.keys(secrets).map(
          env =>
            SECRET_TAG +
            secrets[env].secretName +
            TAG_SEPARATOR +
            secrets[env].secretKey +
            TAG_SEPARATOR +
            env,
        ),
      );

    // Add base image tag if specified
    if (baseImage) {
      tags.push(IMAGE_TAG + baseImage);
    }

    // Add cache tag if specified
    if (metadata.enableCaching !== undefined) {
      tags.push(
        CACHE_TAG +
          (metadata.enableCaching ? TAG_ENABLED_VALUE : TAG_DISABLED_VALUE),
      );
    }

    // Add report tag if specified
    if (metadata.generateHtmlReport !== undefined) {
      tags.push(
        REPORT_TAG +
          (metadata.generateHtmlReport
            ? TAG_ENABLED_VALUE
            : TAG_DISABLED_VALUE),
      );
    }

    // Keep the tags this editor does not manage (e.g. `annotation:`, `label:`
    // or tags from other tools), as `removeAllKaleTags` does: the write below
    // replaces the cell's whole tag list.
    const currentTags: string[] =
      CellUtils.getCellMetaData(notebookPanel.content, index, 'tags') || [];
    const otherTags = currentTags.filter(
      tag =>
        !KALE_TAG_PREFIXES.some(prefix => tag.startsWith(prefix)) &&
        !tag.startsWith(NOTEBOOK_PREFIX),
    );

    return CellUtils.setCellMetaData(
      notebookPanel,
      index,
      'tags',
      tags.concat(otherTags),
    );
  }

  /**
   * Parse the entire notebook cells to change a step name. This happens when
   * the step name of a cell is changed by the user, using Kale's inline tag
   * editor. We need to parse the entire notebook because all the `prev` dependencies
   * specified in the cells must be bound to the new name.
   * @param notebookPanel NotebookPanel object
   * @param oldStepName previous step name
   * @param newStepName new step name
   */
  public static updateKaleCellsTags(
    notebookPanel: NotebookPanel,
    oldStepName: string,
    newStepName: string,
  ) {
    let i: number;
    const allPromises = [];
    for (i = 0; i < notebookPanel.model!.cells.length; i++) {
      const tags: string[] = CellUtils.getCellMetaData(
        notebookPanel.content,
        i,
        'tags',
      ) || [];
      // If there is a prev tag that points to the old name, update it with the
      // new one.
      const newTags: string[] = (tags || [])
        .map(t => {
          if (t === PREV_TAG + oldStepName) {
            return RESERVED_CELL_NAMES.includes(newStepName)
              ? ''
              : PREV_TAG + newStepName;
          } else {
            return t;
          }
        })
        .filter(t => t !== '' && t !== PREV_TAG);
      allPromises.push(
        CellUtils.setCellMetaData(notebookPanel, i, 'tags', newTags),
      );
    }
    Promise.all(allPromises);
  }

  /**
   * Clean up the Kale tags from a cell. After cleaning the cell, loop though
   * the notebook to remove all occurrences of the deleted step name.
   * @param notebook NotebookPanel object
   * @param activeCellIndex The active cell index
   * @param stepName The old name of the active cell to be cleaned.
   */
  public static resetCell(
    notebook: NotebookPanel,
    activeCellIndex: number,
    stepName: string,
  ) {
    const value = '';
    const previousSteps: string[] = [];

    const oldStepName: string = stepName;
    const cellMetadata = {
      prevStepNames: previousSteps,
      stepName: value,
    };
    TagsUtils.setKaleCellTags(
      notebook,
      activeCellIndex,
      cellMetadata
    ).then(oldValue => {
      TagsUtils.updateKaleCellsTags(notebook, oldStepName, value);
    });
  }
  public static removeAllKaleTags(
    notebook: NotebookPanel,
    activeCellIndex: number,
  ) {
    const currentTags: string[] =
      CellUtils.getCellMetaData(
        notebook.content,
        activeCellIndex,
        'tags',
      ) || [];

    // Extract the step name from 'step:<name>' tag before wiping
    const stepTag = currentTags.find(tag => tag.startsWith(STEP_TAG));
    const clearedStepName = stepTag ? stepTag.replace(STEP_TAG, '') : null;

    // Clear all Kale tags from the active cell
    const filteredTags = currentTags.filter(
      tag => !KALE_TAG_PREFIXES.some(prefix => tag.startsWith(prefix)),
    );

    // `notebook_path` is not a tag, so the filter above cannot reach it.
    // Clearing a reference cell has to remove it too, or the cell reads as
    // cleared while still carrying the path it referenced.
    CellUtils.deleteCellMetaData(notebook, activeCellIndex, NOTEBOOK_PATH_KEY);

    CellUtils.setCellMetaData(
      notebook,
      activeCellIndex,
      'tags',
      filteredTags,
    ).then(() => {
      // If this cell had a step name, remove all prev:<stepName> refs
      // from dependent cells using the existing updateKaleCellsTags
      if (clearedStepName) {
        TagsUtils.updateKaleCellsTags(notebook, clearedStepName, '');
      }
    });
  }

  public static cellsToArray(notebook: NotebookPanel) {
    const cells = notebook.model?.cells;
    const cellsArray = [];
    if (cells) {
      for (let index = 0; index < cells.length; index += 1) {
        const cell = cells.get(index);
        cellsArray.push(cell);
      }
    }
    return cellsArray;
  }

  public static removeOldDependencies(
    notebook: NotebookPanel
  ) {
    const cells = notebook.model?.cells;
    if (!cells) {
      return;
    }

    const allSteps = this.getAllSteps(notebook.content);
    const allStepsSet = new Set(allSteps);

    for (let index = 0; index < cells.length; index++) {
      const kaleTags = this.getKaleCellTags(notebook.content, index);
      if (!kaleTags) {
        continue;
      }

      const newPrevStepNames = kaleTags.prevStepNames.filter(
        dep => allStepsSet.has(dep)
      );

      if (newPrevStepNames.length !== kaleTags.prevStepNames.length) {
        const updatedMetadata = {
          ...kaleTags,
          prevStepNames: newPrevStepNames,
        };

        this.setKaleCellTags(notebook, index, updatedMetadata);
      }
    }

  }
}
