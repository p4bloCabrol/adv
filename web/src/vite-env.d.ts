/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Browser key for the Maps Embed API only, restricted to our site (D-26). */
  readonly VITE_GOOGLE_MAPS_EMBED_KEY?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
