<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";
  import logo from "$lib/assets/od-stigma.webp?enhanced";
  import { DISCORD, REPO } from "$lib/books";
</script>

<main class="landing">
  <div class="top-group">
    <enhanced:img
      src={logo}
      alt="Omniscient Reader's Viewpoint Logo"
      class="logo"
      fetchpriority="high"
    />

    <div class="quote-container">
      <p class="quote">
        "There are three ways to survive in a ruined world. I have forgotten
        some of them now. However, one thing is certain: you who are currently
        reading these words will survive."
      </p>
    </div>

    <div class="cta-buttons">
      <a href="/book/" class="outline-btn" data-sveltekit-preload-data>
        <Icon icon="material-symbols:menu-book-outline-rounded" class="size-6" />
        <span>Start Reading</span>
      </a>
      <a href="/download/" class="outline-btn">
        <Icon icon="material-symbols:download" class="size-5" />
        <span>Download EPUB</span>
      </a>
      <a href="/gallery/" class="outline-btn" data-sveltekit-preload-data>
        <Icon icon="material-symbols:imagesmode-outline" class="size-5" />
        <span>Gallery</span>
      </a>
    </div>
  </div>

  <div class="bottom-group">
    <p class="made-by">
      Made with passion by
      <a href="https://github.com/Bittu5134/" target="_blank" rel="noopener noreferrer"
        >Bittu5134</a
      >
    </p>
    <div class="quick-links">
      <a href="/donate/" class="link-btn donate">
        <Icon icon="mdi:heart-outline" class="size-6" />
        <span>Donate</span>
      </a>
      <a href={DISCORD} target="_blank" rel="noopener noreferrer" class="link-btn discord">
        <Icon icon="mingcute:discord-line" class="size-6" />
        <span>Discord</span>
      </a>
      <a href="{REPO}/blob/main/contributing.md" target="_blank" rel="noopener noreferrer" class="link-btn contribute">
        <Icon icon="ri:edit-line" class="size-6" />
        <span>Contribute</span>
      </a>
      <a href="{REPO}#orv-reader" target="_blank" rel="noopener noreferrer" class="link-btn info">
        <Icon icon="mdi:information-outline" class="size-6" />
        <span>Info</span>
      </a>
    </div>
  </div>
</main>

<style>
  .landing {
    min-height: 100dvh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    padding: clamp(2rem, 8vh, 5rem) 1.25rem 2rem;
    color: white;
    text-align: center;
  }

  .top-group {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: clamp(1.25rem, 4vh, 2.5rem);
    margin: auto 0;
  }

  .top-group :global(.logo) {
    width: min(420px, 80vw);
    height: auto;
    filter: drop-shadow(0 0 25px rgba(120, 170, 255, 0.25));
  }

  .quote-container {
    position: relative;
    max-width: 700px;
    padding: 1em 2em;
  }

  .quote-container::before,
  .quote-container::after {
    position: absolute;
    content: "";
    width: 2em;
    height: 1em;
  }

  .quote-container::before {
    left: 0;
    top: 0;
    border-left: 0.15em solid white;
    border-top: 0.15em solid white;
  }

  .quote-container::after {
    right: 0;
    bottom: 0;
    border-right: 0.15em solid white;
    border-bottom: 0.15em solid white;
  }

  .quote {
    font-family: Verdana, Geneva, sans-serif;
    font-style: italic;
    font-size: clamp(0.95rem, 2.2vw, 1.2rem);
    line-height: 1.7;
    color: rgba(255, 255, 255, 0.92);
  }

  .cta-buttons {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 1rem;
  }

  .outline-btn {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: clamp(0.8rem, 2vh, 1rem) clamp(1.5rem, 4vw, 2rem);
    font-size: clamp(0.95rem, 2vw, 1.1rem);
    font-weight: 600;
    color: white;
    border: 2px solid white;
    background: transparent;
    transition: all 0.3s ease;
  }

  .outline-btn:hover {
    background: rgba(255, 255, 255, 0.1);
    transform: translateY(-2px);
  }

  .bottom-group {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1rem;
    margin-top: 2rem;
  }

  .made-by {
    color: rgba(255, 255, 255, 0.7);
    font-size: 0.95rem;
  }

  .made-by a {
    color: white;
    font-weight: bold;
    animation: glow 3s ease-in-out infinite;
  }

  @keyframes glow {
    0%,
    100% {
      text-shadow: 0 0 4px rgba(255, 255, 255, 0.3);
    }
    50% {
      text-shadow:
        0 0 10px rgba(120, 170, 255, 0.9),
        0 0 20px rgba(120, 170, 255, 0.5);
    }
  }

  .quick-links {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 0.75rem;
  }

  .link-btn {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.5rem 1rem;
    color: rgba(255, 255, 255, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.3);
    border-radius: 999px;
    background: rgba(0, 0, 0, 0.3);
    backdrop-filter: blur(6px);
    transition: all 0.25s ease;
  }

  .link-btn.donate:hover {
    color: #ff6b6b;
    border-color: #ff6b6b;
  }
  .link-btn.discord:hover {
    color: #57f287;
    border-color: #57f287;
  }
  .link-btn.contribute:hover {
    color: #ffb74d;
    border-color: #ffb74d;
  }
  .link-btn.info:hover {
    color: #4dabf7;
    border-color: #4dabf7;
  }
</style>
