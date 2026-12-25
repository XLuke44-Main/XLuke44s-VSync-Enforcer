# XLuke44's VSync Enforcer

Dedicated Risugami's Modloader Mod For Minecraft Alpha 1.1.2_01 That Enables VSync and keeps it permanently enabled.

## Compilation Support

**Linux only.** Other operating systems are not supported.

## Compilation

Due to licensing restrictions, minecraft jar cannot be redistributed with this project.

To compile the mod:

1. Legally obtain the original **Minecraft Alpha 1.1.2_01** client jar.
2. Place it in the `inputs` directory.
3. Rename it to `minecraft-a1.1.2_01-client.jar`.
4. Run the compilation script:

```bash
./compile.bash
```

The compiled mod is generated at `build/XLuke44s-VSync-Enforcer-1.2.jar`.

## Installation

Install the compiled jar through Prism Launcher's **Add to Minecraft.jar** feature.

## Scripts

- `build.bash` – Builds the project.
- `clean.bash` – Deletes the build directory.
- `compile.bash` – Runs `clean.bash` followed by `build.bash`.
