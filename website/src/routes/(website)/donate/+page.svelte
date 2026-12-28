<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";

  let btc = "bc1qu3vqcvfgzhwagpsyqcgcqs94vtymm6eagm2sw3";
  let eth = "0x9Ed0416c9083E836aB3C855e08b54BE77eff6c7B";
  let sol = "BEXMTBvrN9zC52LqR8rLxnMSWRhL52kSUiWx7ePnCDQE";
  let copiedCoin = $state<string | null>(null);

  async function copy(label: string, text: string) {
    await navigator.clipboard.writeText(text);
    copiedCoin = label;
    setTimeout(() => {
      if (copiedCoin === label) copiedCoin = null;
    }, 1500);
  }
</script>

<div class="flex flex-col items-center justify-center min-h-dvh p-6">
  <div
    class="max-w-3xl w-full bg-base-300/80 backdrop-blur-xl border border-white/10 rounded-2xl p-8 shadow-2xl relative overflow-hidden"
  >
    <div class="absolute -top-10 -right-10 opacity-5 pointer-events-none">
      <Icon icon="mdi:star-four-points" class="size-64" />
    </div>

    <header class="text-center mb-8 relative z-10">
      <h1 class="text-4xl font-bold text-primary mb-2">
        Support <a href="/" class="hover:text-secondary transition-colors"
          >ORV-Reader</a
        >
      </h1>
      <p class="text-base-content/85 italic text-sm">
        "Every small contribution helps us keep the lights on and the story
        alive for everyone."
      </p>
    </header>

    <div class="space-y-6 relative z-10">
      <section
        class="bg-[#ffb74d]/10 p-6 rounded-xl border border-[#ffb74d]/30 shadow-[0_4px_20px_rgba(255,183,77,0.1)] relative overflow-hidden"
      >
        <div class="flex items-center gap-2 mb-3">
          <Icon icon="mdi:patreon" class="text-[#ffb74d] size-6" />
          <h2 class="text-xl font-semibold text-[#ffb74d]">Patreon</h2>
        </div>
        <p class="text-sm text-base-content/80 mb-5">
          Support the project directly on Patreon to help with server costs and
          get exclusive updates.
        </p>
        <a
          href="https://www.patreon.com/cw/LazyBittu"
          target="_blank"
          rel="noopener noreferrer"
          class="flex items-center justify-center gap-2 w-full py-3 rounded-lg bg-[#ffb74d] text-[#1a1a2e] font-bold hover:bg-[#ffa726] hover:scale-[1.01] transition-all shadow-lg"
        >
          <Icon icon="mdi:patreon" class="size-5" />
          Become a Patron
        </a>
      </section>

      <section
        class="bg-base-200/80 p-6 rounded-xl border border-white/5 shadow-inner"
      >
        <div class="flex items-center gap-2 mb-4">
          <Icon icon="mdi:gift" class="text-secondary size-6" />
          <h2 class="text-xl font-semibold text-secondary">Gift Cards</h2>
        </div>

        <ul class="space-y-3 text-sm">
          <li>
            <a
              href="https://www.eneba.com/store/eneba-gift-cards"
              target="_blank"
              class="flex items-center gap-2 hover:text-primary transition-colors font-bold"
            >
              <Icon icon="mdi:wallet" /> Eneba Wallet
            </a>
          </li>
          <li>
            <a
              href="https://store.steampowered.com/digitalgiftcards/selectgiftcard"
              target="_blank"
              class="flex items-center gap-2 hover:text-primary transition-colors font-bold"
            >
              <Icon icon="mdi:steam" /> Steam Wallet / Digital Gift Card
            </a>
          </li>
          <li>
            <a
              href="https://store.steampowered.com/wishlist/id/BittuX?sort=topsellers"
              target="_blank"
              class="flex items-center gap-2 hover:text-primary transition-colors font-bold"
            >
              <Icon icon="mdi:controller-classic" /> Gift a Wishlisted Game
            </a>
          </li>
        </ul>
        <p class="mt-5 font-light text-sm">
          You can also send other things besides gift cards — feel free to
          discuss it with me on Discord or email.
        </p>
      </section>

      <section
        class="bg-black/20 p-6 rounded-xl border border-white/5 flex flex-col md:flex-row justify-around items-center gap-6 text-center md:text-left"
      >
        <div class="flex flex-col gap-1">
          <p class="text-xs uppercase tracking-widest opacity-80">
            Steam Identity
          </p>
          <a
            href="https://steamcommunity.com/id/BittuX"
            class="flex items-center gap-2 text-sm text-primary hover:underline"
            target="_blank"
          >
            <Icon icon="mdi:steam" /> BittuX
          </a>
        </div>
        <div class="flex flex-col gap-1">
          <p class="text-xs uppercase tracking-widest opacity-80">
            Discord
          </p>
          <span class="flex items-center gap-2 text-sm text-primary">
            <Icon icon="mdi:discord" /> @bittu5134
          </span>
        </div>
        <div class="flex flex-col gap-1">
          <p class="text-xs uppercase tracking-widest opacity-80">Email</p>
          <a
            href="mailto:ssr7a5134@gmail.com"
            class="flex items-center gap-2 text-sm text-primary hover:underline"
          >
            <Icon icon="mdi:email" /> ssr7a5134@gmail.com
          </a>
        </div>
      </section>

      <section
        class="bg-base-200/80 p-6 rounded-xl border border-white/5 shadow-inner"
      >
        <div class="flex items-center gap-2 mb-4">
          <Icon icon="mdi:currency-btc" class="text-accent size-6" />
          <h2 class="text-xl font-semibold text-accent">Crypto Wallets</h2>
        </div>

        <div class="grid gap-4">
          {#each [{ label: "Bitcoin (BTC)", val: btc }, { label: "Ethereum (ETH)", val: eth }, { label: "Solana (SOL)", val: sol }] as coin}
            <div class="space-y-1">
              <p class="text-[11px] uppercase tracking-widest opacity-80 ml-1">
                {coin.label}
              </p>
              <button
                type="button"
                onclick={() => copy(coin.label, coin.val)}
                class="w-full text-left font-mono text-xs md:text-sm p-4 bg-black/40 rounded-lg hover:bg-black/60 border border-white/5 hover:border-primary/50 transition-all break-all group cursor-pointer"
              >
                <span class="block">{coin.val}</span>
                <span
                  class="block text-[11px] mt-2 transition-opacity {copiedCoin ===
                  coin.label
                    ? 'text-success opacity-100'
                    : 'text-primary opacity-0 group-hover:opacity-100'}"
                >
                  {copiedCoin === coin.label
                    ? "Copied to Clipboard!"
                    : "Click to copy address"}
                </span>
              </button>
            </div>
          {/each}
        </div>
      </section>
    </div>

    <footer class="mt-8 text-center relative z-10">
      <a
        href="/"
        class="btn btn-ghost btn-sm text-base-content/75 hover:text-primary transition-colors"
      >
        <Icon icon="mdi:arrow-left" /> Return to Home
      </a>
    </footer>
  </div>
</div>
