# Changelog

All notable changes to this project will be documented in this file.

## [2.4.0] - 2026-12-16

### Bug Fixes

- Run the Playwright UI tests in CI (#982)
- Accept negative numbers in pipeline parameters (#984)
- Allow comments in the pipeline-metrics cell (#986)
- Fix the annoying error popup (#1000)
- *(ci)* Pin build inputs and limit workflow permissions (#1018)
- *(backend)* Handle async functions in AST parsing utilities (#892)
- *(backend)* Report a clear error when pipeline parameter names collide (#981)
- Map the --docker_image CLI flag to the base_image config field (#1002)
- *(frontend)* Keep non-Kale tags when updating a cell's Kale tags (#1025)
- *(backend)* Reject output paths outside the project directory (#1014)
- *(frontend)* Validate experiment names the way KFP does (#1027)
- *(frontend)* Don't save invalid or duplicate step names (#1032)
- Fix UI tests failure (#1042)
- *(backend)* Save marshal fallback artifacts to the configured path (#1016)
- *(frontend)* Show notebook metadata when KFP is disconnected (#966)
- *(frontend)* Clear the notebook: tag and notebook_path with the cell (#974)
- *(frontend)* Break shared references to DefaultState metadata (#868)

### Build

- *(deps)* Bump virtualenv from 21.1.0 to 21.7.12 (#997)
- *(deps)* Bump ip-address from 10.4.0 to 10.7.2 in /labextension/ui-tests (#994)
- *(deps)* Bump urllib3 from 2.7.0 to 2.8.0 (#996)
- *(deps)* Bump oauthlib from 3.3.1 to 4.0.0 (#999)
- *(deps)* Bump virtualenv from 21.7.12 to 21.7.13 (#1003)
- *(deps)* Bump fast-uri from 3.1.7 to 3.1.8 in /labextension (#1005)
- *(deps)* Bump dompurify from 3.4.13 to 3.4.16 in /labextension (#1006)
- *(deps)* Bump ip-address from 10.4.0 to 10.7.3 in /labextension (#1008)
- *(deps)* Bump brace-expansion from 1.1.12 to 1.1.21 in /labextension (#1009)
- *(deps)* Bump dompurify from 3.4.13 to 3.4.16 in /labextension/ui-tests (#1011)
- *(deps)* Bump brace-expansion from 5.0.9 to 5.0.12 in /labextension/ui-tests (#1012)
- *(deps)* Bump fast-uri from 3.1.4 to 3.1.8 in /labextension/ui-tests (#1017)
- *(deps)* Bump shell-quote from 1.9.0 to 1.12.0 in /labextension (#1019)
- *(deps)* Bump source-map-js from 1.2.1 to 1.2.2 in /labextension (#1020)
- *(deps)* Bump source-map-js from 1.2.1 to 1.2.2 in /labextension/ui-tests (#1021)
- *(deps)* Bump handlebars from 4.7.8 to 4.7.10 in /labextension (#1022)
- *(deps)* Bump filelock from 3.25.0 to 4.2.1 (#1036)
- *(deps)* Bump postcss-selector-parser from 6.1.4 to 6.1.5 in /labextension (#1039)
- *(deps)* Bump pyasn1 from 0.6.4 to 0.6.5 (#1043)
- *(deps)* Bump systeminformation from 5.31.17 to 5.33.18 in /labextension/ui-tests (#1038)
- *(deps)* Bump tornado from 6.5.10 to 6.6 (#1037)
- *(deps)* Bump certifi from 2026.2.25 to 2026.10.18 (#1035)
- *(deps)* Bump notebook from 7.5.6 to 7.6.3 (#1004)
- *(deps)* Bump virtualenv from 21.14.5 to 21.14.13 (#1034)
- *(deps)* Bump nbconvert from 7.17.1 to 7.17.2 (#1045)
- *(deps)* Bump fast-uri from 3.1.8 to 3.1.9 in /labextension (#1046)
- *(deps)* Bump soupsieve from 2.8.4 to 4.0 (#1051)
- *(deps)* Bump oauthlib from 4.0.0 to 4.0.1 (#1049)
- *(deps)* Bump tornado from 6.6 to 6.6.1 (#1052)
- *(deps)* Bump dompurify from 3.4.16 to 3.4.17 in /labextension (#1048)
- *(deps)* Bump fast-uri from 3.1.8 to 3.1.9 in /labextension/ui-tests (#1056)
- *(deps)* Bump dompurify from 3.4.16 to 3.4.18 in /labextension/ui-tests (#1058)
- *(deps)* Bump ip-address from 10.7.3 to 10.7.6 in /labextension (#1057)
- *(deps)* Bump ip-address from 10.7.2 to 10.7.6 in /labextension/ui-tests (#1059)
- *(deps)* Bump lodash from 4.17.23 to 4.18.1 in /labextension (#1044)
- *(deps)* Bump mistune from 3.3.3 to 3.3.4 (#1065)
- *(deps)* Bump filelock from 4.2.1 to 4.3.0 (#1069)
- *(deps)* Bump cross-spawn from 7.0.6 to 7.1.2 in /labextension (#1066)
- *(deps)* Bump dompurify from 3.4.17 to 3.5.1 in /labextension (#1067)
- *(deps)* Bump dompurify from 3.4.18 to 3.5.1 in /labextension/ui-tests (#1068)
- *(deps)* Bump terser from 5.44.1 to 5.51.4 in /labextension (#1070)
- *(deps)* Bump ws from 8.21.0 to 8.23.1 in /labextension (#1072)

### Documentation

- Document multi-notebook composition (#961)
- Update the roadmap for 2027 (#1074)

### Features

- *(frontend)* Support named runtime images (#1010)
- Add step memory limits and show only GPU limits as a GPU request (#1030)
- Improve local KFP development workflow (#970)
- Support CPU limits for a step (#1050)

### Miscellaneous

- Update pypi publish action to latest version (#989)
- Bump main branch version to 2.3.1a1 (#993)
- *(deps)* Bump tornado jupyter-server and jupyterlab-server (#1028)
- Add VS Code run/debug configurations (#1047)
- Add AGENTS.md and agent configuration (#1071)

Signed-off-by: github-actions[bot] <github-actions[bot]@users.noreply.github.com>
Co-authored-by: ederign <531351+ederign@users.noreply.github.com>
