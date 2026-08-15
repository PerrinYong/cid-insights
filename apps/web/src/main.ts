import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import { loadPresentation } from './data/serving'
import { installPresentationLabels } from './taxonomy/labels'
import './styles/tokens.css'
import './styles/base.css'

createApp(App).use(router).mount('#app')

// Presentation metadata enriches labels, but it must never delay the first usable shell.
window.setTimeout(() => {
  void loadPresentation()
    .then(installPresentationLabels)
    .catch(() => {
      // The static labels remain a safe fallback when presentation metadata is unavailable.
    })
}, 1_000)
