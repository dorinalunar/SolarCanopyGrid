# GenLayer Studio Dev Deployment Guide (Chain ID 61997)

## Target Network
- **Environment:** GenLayer Studio Dev
- **Chain ID:** `61997` (`0xf22d`)
- **Studio URL:** `https://studio-dev.genlayer.com`
- **Explorer URL:** `https://explorer-studio-dev.genlayer.com`

## Deployment Steps
1. Open [GenLayer Studio Dev](https://studio-dev.genlayer.com) and connect your deployer wallet.
2. Upload `contracts/SolarCanopyGrid.py`.
3. Confirm line 1 starts directly with:
   `# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }`
4. Deploy `SolarCanopyGrid` (constructor takes no parameters).
5. Test with a valid NYC BIN (for example `1001005`) via `register_building_canopy(1001005)` and inspect `get_building_canopy(1001005)`.
