package justfatlard.bamboo_spikes.gametest;

import justfatlard.bamboo_spikes.Main;
import justfatlard.pandorical.gametest.CreativePlacing;
import justfatlard.pandorical.gametest.Smoke;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.Items;

/** The spikes sit in Natural Blocks straight after the bamboo they are made of, not in a tab of their own. */
public final class CreativeTabPlacing implements FabricClientGameTest {
	private static final String MOD_ID = "bamboo-spikes-justfatlard";

	@Override
	public void runTest(ClientGameTestContext context) {
		Smoke.run(context, MOD_ID, session -> CreativePlacing.check(session, MOD_ID)
			.after(CreativeModeTabs.NATURAL_BLOCKS, Items.BAMBOO, Main.BAMBOO_SPIKES_ITEM)
			.verify());
		System.out.println("[bamboo-spikes test] PASSED CreativeTabPlacing");
	}
}
