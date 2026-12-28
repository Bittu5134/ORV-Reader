<script lang="ts">
  import { BOOKS, BOOK_IDS, LIBRARY } from "$lib/books";

  // Only books the build found chapters for
  const books = BOOK_IDS.filter((id) => LIBRARY[id]).map((id) => BOOKS[id]);
</script>

<svelte:head>
  <title>Library | ORV-Reader</title>
</svelte:head>

<main class="min-h-dvh flex flex-col items-center justify-center px-6 py-20">
  <h1 class="sr-only">Library</h1>
  <div class="flex flex-wrap justify-center gap-[clamp(1.5rem,5vw,4rem)]">
    {#each books as book}
      <a
        href="/book/{book.id}/"
        class="story-card group"
        data-sveltekit-preload-data
      >
        <enhanced:img
          src={book.cover}
          alt="{book.title} cover"
          sizes="(min-width: 768px) 300px, 70vw"
          class="w-full h-auto transition-transform duration-500 group-hover:scale-105"
          fetchpriority="high"
        />
        <span class="caption">{book.cardLabel}</span>
      </a>
    {/each}
  </div>
</main>

<style>
  .story-card {
    position: relative;
    display: block;
    width: min(300px, 70vw);
    overflow: hidden;
    border: 1px solid rgba(255, 255, 255, 0.3);
    border-radius: 8px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.6);
    transition:
      transform 0.3s ease,
      box-shadow 0.3s ease;
  }

  .story-card:hover {
    transform: translateY(-6px);
    box-shadow: 0 16px 40px rgba(38, 118, 216, 0.35);
  }

  .caption {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    padding: 0.8rem 1rem;
    color: white;
    font-weight: bold;
    text-align: center;
    background: rgba(0, 0, 0, 0.45);
    backdrop-filter: blur(8px);
    border-top: 1px solid rgba(255, 255, 255, 0.2);
  }
</style>
