package net.minecraft.client;

import org.lwjgl.opengl.Display;

public final class VSyncHelper {
    private VSyncHelper() {
    }

    public static void create() {
        Display.setVSyncEnabled(true);
        Display.create();
        Display.setVSyncEnabled(true);
    }

    public static void update() {
        Display.setVSyncEnabled(true);
        Display.update();
    }
}
