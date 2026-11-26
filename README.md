# XLuke44's VSync Enforcer 1.0

Dedicated mod for **Minecraft Alpha 1.1.2_01** that enables VSync and keeps it permanently enabled.

## Compilation Support

**Linux only.** Other operating systems are not supported.

## Dependencies and Compilation

Due to licensing restrictions, the Minecraft JAR cannot be redistributed with this project.

To compile the mod, you must own a copy of Minecraft and obtain the original client JAR:

1. Use a Minecraft launcher to download **Minecraft Alpha 1.1.2_01**.
2. Place the downloaded client JAR in the `inputs` directory.
3. Rename it to `minecraft-a1.1.2_01-client.jar`.
4. Run the compilation script:

```bash
./compile.bash
```

## Scripts

- `build.bash` – Builds the project.
- `clean.bash` – Deletes the build directory.
- `compile.bash` – Runs `clean.bash` followed by `build.bash`.
