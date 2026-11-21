import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import './styles/tokens.css'
import './styles/base.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'explore', component: () => import('./views/ExplorerView.vue') },
    { path: '/fonte/:docId', name: 'source', component: () => import('./views/SourceView.vue') },
    { path: '/revisao', name: 'review', component: () => import('./views/ReviewView.vue') },
    { path: '/corpus', name: 'corpus', component: () => import('./views/CorpusView.vue') },
    { path: '/avaliacao', name: 'eval', component: () => import('./views/EvaluationView.vue') },
    { path: '/sistema', name: 'system', component: () => import('./views/SystemView.vue') },
  ],
})

router.afterEach((to) => {
  const titles: Record<string, string> = {
    explore: 'Explorar',
    source: 'Fonte',
    review: 'Revisão',
    corpus: 'Corpus',
    eval: 'Avaliação',
    system: 'Sistema de design',
  }
  document.title = `${titles[String(to.name)] ?? 'RockPhys Atlas'} | RockPhys Atlas`
})

createApp(App).use(router).mount('#app')
