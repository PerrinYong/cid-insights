<script setup lang="ts">
import { recordOutbound } from '@/analytics'
import { aboutEn, aboutZh, blog, directory, github } from '@/content/about'
import { english } from '@/locale'

const copy = english ? aboutEn : aboutZh
</script>

<template>
  <article class="about">
    <header>
      <h1>{{ copy.page.heading }}</h1>
      <p>{{ copy.page.description }}</p>
    </header>
    <section>
      <h2>{{ copy.value }}</h2>
      <div>
        <p>{{ copy.example }}</p>
        <p>{{ copy.follow }}</p>
        <div class="links">
          <RouterLink v-for="link in copy.links" :key="link.path" :to="link.path">
            {{ link.label }} <span aria-hidden="true">→</span>
          </RouterLink>
        </div>
      </div>
    </section>
    <section>
      <h2>{{ copy.source }}</h2>
      <div>
        <p>{{ copy.origin }}</p>
        <a :href="directory" target="_blank" rel="noopener noreferrer" @click="recordOutbound($event, 'directory')">
          1c7/chinese-independent-developer <span aria-hidden="true">↗</span>
        </a>
        <p>{{ copy.method }}</p>
        <p class="limits">{{ copy.limits }}</p>
      </div>
    </section>
    <section>
      <h2>{{ copy.author }}</h2>
      <div>
        <h3>{{ copy.name }}</h3>
        <p>{{ copy.bio }}</p>
        <div class="links">
          <a :href="github" target="_blank" rel="noopener noreferrer" @click="recordOutbound($event, 'author')">
            GitHub · PerrinYong <span aria-hidden="true">↗</span>
          </a>
          <a :href="blog" target="_blank" rel="noopener noreferrer" @click="recordOutbound($event, 'author')">
            {{ copy.blogLabel }} <span aria-hidden="true">↗</span>
          </a>
        </div>
      </div>
    </section>
  </article>
</template>

<style scoped>
.about { max-width: 960px; margin: 0 auto; padding: clamp(36px, 6vw, 80px) 12px 0; }
header { max-width: 780px; margin-bottom: clamp(32px, 5vw, 56px); }
h1 { margin-bottom: 20px; font-size: clamp(30px, 4vw, 46px); letter-spacing: -.035em; }
header p { font-size: clamp(17px, 2vw, 20px); }
section { display: grid; grid-template-columns: 25% minmax(0, 1fr); gap: 32px; padding: 36px 0; border-top: 1px solid var(--line); }
h2, h3 { margin: 0; font-size: 20px; }
section > div { display: grid; justify-items: start; gap: 16px; }
p { margin: 0; color: var(--ink-soft); line-height: 1.85; }
.limits { border-left: 2px solid var(--line-strong); padding-left: 16px; font-size: 15px; }
.links { display: flex; gap: 8px 24px; flex-wrap: wrap; }
a { color: var(--blue); font-size: 15px; font-weight: 600; overflow-wrap: anywhere; }
a:hover { text-decoration: underline; text-underline-offset: 4px; }
@media (max-width: 760px) {
  .about { padding-inline: 6px; }
  section { grid-template-columns: minmax(0, 1fr); padding: 26px 0; gap: 16px; }
  section > div { gap: 12px; }
  h3 { font-size: 17px; }
}
</style>
