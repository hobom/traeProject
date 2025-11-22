<template>
  <el-container class="app-container">
    <!-- 侧边栏 -->
    <el-aside width="240px" class="sidebar">
      <Sidebar />
    </el-aside>
    
    <el-container>
      <!-- 顶部导航栏 -->
      <el-header class="header">
        <TopNav />
      </el-header>
      
      <!-- 主内容区 -->
      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
      
      <!-- 页脚 -->
      <el-footer class="footer">
        <p>© 2024 Trae AI 智能视频分析平台</p>
      </el-footer>
    </el-container>
  </el-container>
</template>

<script>
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useStore } from 'vuex'
import Sidebar from './components/layout/Sidebar.vue'
import TopNav from './components/layout/TopNav.vue'

export default {
  name: 'App',
  components: {
    Sidebar,
    TopNav
  },
  setup() {
    const router = useRouter()
    const route = useRoute()
    const store = useStore()
    
    // 检查登录状态
    onMounted(() => {
      const token = localStorage.getItem('token')
      if (!token && route.path !== '/login') {
        router.push('/login')
      } else if (token) {
        // 从localStorage恢复用户信息
        const userInfo = localStorage.getItem('userInfo')
        if (userInfo) {
          store.commit('setUserInfo', JSON.parse(userInfo))
        }
      }
    })
    
    return {}
  }
}
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif;
}

.app-container {
  height: 100vh;
  overflow: hidden;
}

.sidebar {
  background-color: #001529;
  color: #fff;
  overflow-y: auto;
}

.header {
  background-color: #fff;
  border-bottom: 1px solid #e6e6e6;
  padding: 0;
}

.main-content {
  padding: 20px;
  overflow-y: auto;
  background-color: #f5f7fa;
}

.footer {
  text-align: center;
  padding: 10px;
  background-color: #fff;
  border-top: 1px solid #e6e6e6;
}

/* 过渡动画 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>