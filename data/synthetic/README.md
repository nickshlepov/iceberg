# Synthetic sites

Fictional websites used to test the ICEBERG arms. Each site has planted
privacy issues and false signals, recorded in a private answer key that is
never stored in this repository.

## Layout

| Folder | Contents |
|---|---|
| `sites/` | The fictional websites, one folder each (`dev-01`, `dev-02`, ...) |
| `stubs/` | Offline stand-ins for third-party scripts and pages. `stubs.json` says which address each one answers |
| `clickpaths/` | Which buttons the capture harness presses to accept or reject, where the banner and the privacy notice are, per site |
| `specs/` | Spec files for the site generator (`src/generator/`): each site as facts only. Specs for pretest and test sites live with those private sites, never here |
| `expected/` | Observed banner controls, and cookie names and third-party hosts per state, one file per dev site, checked by `tests/test_capture.py`. Expected files for pretest and test sites live with those private sites, never here |

## Rules

1. Nothing in a site may hint at its issues: no comments, file names or text
   that name an issue type, a planted problem or a false signal.
2. Any change to `stubs/` changes every site's behaviour, so every site must
   be captured again and checked against its answer key.
3. Pretest and test sites never go here. They stay private until the test
   results are final.
4. No real traffic: during capture, the browser can reach only the local test
   server. Every other address is answered by a stand-in or blocked.
5. Every tracking ID in a site is deliberately invalid (for example
   `G-TEST-ICEBERG`, `000000000000000`), so that a visit outside the harness
   can never send data into someone else's real account.
