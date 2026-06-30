<!-- 盯盘监控页 -->
<template>
  <div>
    <a-card title="自选股盯盘" style="margin-bottom:16px">
      <a-alert
        message="⚠️ 风险提示：盯盘信号仅供参考，不构成投资建议，请根据自身判断操作，投资有风险"
        type="warning"
        show-icon
        style="margin-bottom:12px"
      />
      <a-space>
        <a-input
          v-model:value="newCode"
          placeholder="添加自选股代码，如 000001.SZ"
          style="width:220px"
          @press-enter="addStock"
        />
        <a-button @click="addStock">添加</a-button>
      </a-space>
      <a-divider />
      <a-tag
        v-for="code in watchlist"
        :key="code"
        closable
        @close="removeStock(code)"
        style="margin:4px"
      >{{ code }}</a-tag>
    </a-card>

    <a-card title="信号记录">
      <a-empty v-if="signals.length === 0" description="暂无信号，等待盯盘服务扫描..." />
      <a-list v-else :data-source="signals" size="small">
        <template #renderItem="{ item }">
          <a-list-item>
            <a-tag :color="item.signal === '买入' ? 'green' : 'red'">{{ item.signal }}</a-tag>
            <b>{{ item.ts_code }}</b>
            现价 {{ item.current_price }}
            <a-tag :color="item.confidence === '高' ? 'red' : 'orange'">{{ item.confidence }}置信度</a-tag>
            <span style="color:#999; font-size:12px">{{ item.triggers?.join(' | ') }}</span>
          </a-list-item>
        </template>
      </a-list>
    </a-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const newCode = ref('')
const watchlist = ref([])
const signals = ref([])

function addStock() {
  const code = newCode.value.trim().toUpperCase()
  if (code && !watchlist.value.includes(code)) {
    watchlist.value.push(code)
    newCode.value = ''
  }
}
function removeStock(code) {
  watchlist.value = watchlist.value.filter(c => c !== code)
}
</script>
