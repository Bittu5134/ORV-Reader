import rawGalleryData from "$lib/gallery.json";
import type { GalleryData } from "$lib/gallery/types";
import type { PageServerLoad } from "./$types";

export const prerender = true;

export const load: PageServerLoad = () => ({
  galleryData: rawGalleryData as unknown as GalleryData,
});
