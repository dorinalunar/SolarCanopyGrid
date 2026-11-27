# GenLayer Studio Dev Deployment (Chain ID 61997)

## Live Deployment
- **Network:** GenLayer Studio Dev (`Chain ID: 61997` / `0xf22d`)
- **Contract Address:** `0xE9Da2A3A897A42609FA6Cc56520c3BAE7ecB87e6`
- **Studio Import:** https://studio-dev.genlayer.com/?import-contract=0xE9Da2A3A897A42609FA6Cc56520c3BAE7ecB87e6
- **Explorer:** https://explorer-studio-dev.genlayer.com/address/0xE9Da2A3A897A42609FA6Cc56520c3BAE7ecB87e6
- **Contract File:** `contracts/SolarCanopyGrid.py`
- **SHA-256:** `e25b370799dc011004cca8740263e84668b67cdcefb775ddffc52dae0d83bc22`

## Deployment Notes
1. `contracts/SolarCanopyGrid.py` starts directly with the dependency directive:
   `# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }`
2. Constructor takes no parameters.
3. Verify protocol state via read call `get_survey_stats()` or register a valid NYC BIN via `register_building_canopy(1001005)`.
