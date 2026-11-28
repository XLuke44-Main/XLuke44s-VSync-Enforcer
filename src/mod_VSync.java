public final class mod_VSync extends BaseMod {
    public mod_VSync() {
        net.minecraft.client.VSyncHelper.startEnforcer();
    }
    public String Version() {
        return "XLuke44's VSync Enforcer 1.1";
    }
}
