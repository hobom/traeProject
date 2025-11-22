<template>
  <div class="sidebar-container">
    <!-- 品牌标识 -->
    <div class="sidebar-brand" @click="toggleSidebar">
      <img src="@/assets/logo.png" alt="Trae AI" class="brand-logo" v-if="!sidebarCollapsed" />
      <el-icon v-else><el-icon-aim /></el-icon>
      <h1 class="brand-title" v-if="!sidebarCollapsed">Trae AI</h1>
    </div>
    
    <!-- 菜单列表 -->
    <el-menu
      :default-active="activePath"
      class="el-menu-vertical"
      background-color="#001529"
      text-color="#fff"
      active-text-color="#409EFF"
      :collapse="sidebarCollapsed"
      :collapse-transition="false"
      @select="handleMenuSelect"
    >
      <el-menu-item index="/dashboard">
        <template #title>
          <el-icon><el-icon-data-line /></el-icon>
          <span>控制台</span>
        </template>
      </el-menu-item>
      
      <el-menu-item index="/models">
        <template #title>
          <el-icon><el-icon-s-operation /></el-icon>
          <span>模型管理</span>
        </template>
      </el-menu-item>
      
      <el-menu-item index="/streams">
        <template #title>
          <el-icon><el-icon-video-camera /></el-icon>
          <span>视频流管理</span>
        </template>
      </el-menu-item>
      
      <el-menu-item index="/tasks">
        <template #title>
          <el-icon><el-icon-document /></el-icon>
          <span>任务管理</span>
        </template>
      </el-menu-item>
      
      <el-menu-item index="/alerts">
        <template #title>
          <el-icon><el-icon-warning /></el-icon>
          <span>告警管理</span>
        </template>
      </el-menu-item>
      
      <!-- 管理员菜单 -->
      <template v-if="isAdmin">
        <el-menu-item index="/users">
          <template #title>
            <el-icon><el-icon-user /></el-icon>
            <span>用户管理</span>
          </template>
        </el-menu-item>
        
        <el-menu-item index="/system">
          <template #title>
            <el-icon><el-icon-setting /></el-icon>
            <span>系统设置</span>
          </template>
        </el-menu-item>
      </template>
    </el-menu>
    
    <!-- 折叠按钮 -->
    <div class="sidebar-collapse-btn" @click="toggleSidebar">
      <el-icon v-if="sidebarCollapsed"><el-icon-arrow-right /></el-icon>
      <el-icon v-else><el-icon-arrow-left /></el-icon>
    </div>
  </div>
</template>

<script>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useStore } from 'vuex'

export default {
  name: 'Sidebar',
  setup() {
    const route = useRoute()
    const router = useRouter()
    const store = useStore()
    
    // 计算当前激活的路径
    const activePath = computed(() => {
      return route.path
    })
    
    // 侧边栏折叠状态
    const sidebarCollapsed = computed(() => {
      return store.state.sidebar.collapsed
    })
    
    // 是否为管理员
    const isAdmin = computed(() => {
      return store.getters.isAdmin
    })
    
    // 切换侧边栏折叠状态
    const toggleSidebar = () => {
      store.commit('toggleSidebar')
    }
    
    // 处理菜单选择
    const handleMenuSelect = (index) => {
      router.push(index)
    }
    
    return {
      activePath,
      sidebarCollapsed,
      isAdmin,
      toggleSidebar,
      handleMenuSelect
    }
  }
}
</script>

<style scoped>
.sidebar-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  background-color: #001529;
}

.sidebar-brand {
  height: 60px;
  display: flex;
  align-items: center;
  padding: 0 20px;
  cursor: pointer;
  user-select: none;
  border-bottom: 1px solid #1f2937;
}

.brand-logo {
  height: 32px;
  margin-right: 10px;
}

.brand-title {
  font-size: 20px;
  font-weight: 600;
  color: #fff;
  margin: 0;
}

.el-menu-vertical {
  border-right: none;
  flex: 1;
  overflow-y: auto;
}

.sidebar-collapse-btn {
  position: absolute;
  right: -8px;
  top: 50%;
  transform: translateY(-50%);
  width: 16px;
  height: 40px;
  background-color: #001529;
  border-radius: 0 8px 8px 0;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #fff;
  z-index: 10;
  transition: all 0.3s;
}

.sidebar-collapse-btn:hover {
  background-color: #1890ff;
}

/* 滚动条样式 */
.el-menu-vertical::-webkit-scrollbar {
  width: 4px;
}

.el-menu-vertical::-webkit-scrollbar-track {
  background: rgba(255, 255, 255, 0.1);
}

.el-menu-vertical::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.3);
  border-radius: 2px;
}

.el-menu-vertical::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.5);
}
</style>