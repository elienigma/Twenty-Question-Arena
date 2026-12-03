<script setup lang="ts">
import page from '../../twenty/arena_static/index.html?raw'
import '../../twenty/arena_static/style.css'

const body = page.split('<body>')[1].split('</body>')[0]

onMounted(async () => {
  await import('../../twenty/arena_static/app.js')
})
</script>

<template>
  <div v-html="body" />
</template>
