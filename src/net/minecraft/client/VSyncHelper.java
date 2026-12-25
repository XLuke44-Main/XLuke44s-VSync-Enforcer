package net.minecraft.client;
import org.lwjgl.opengl.Display;
public final class VSyncHelper implements Runnable {
    private static Thread enforcerThread;
    private VSyncHelper() {
    }
    public static synchronized void startEnforcer() {
        Display.setVSyncEnabled(true);
        if (enforcerThread != null) {
            return;
        }
        enforcerThread = new Thread(new VSyncHelper(), "XLuke44-VSync-Enforcer");
        enforcerThread.setDaemon(true);
        enforcerThread.start();
    }
    public void run() {
        while (true) {
            Display.setVSyncEnabled(true);
            try {
                Thread.sleep(16L);
            } catch (InterruptedException ignored) {
            }
        }
    }
}
