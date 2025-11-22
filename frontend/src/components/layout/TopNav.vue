<template>
  <div class="top-nav">
    <div class="nav-left">
      <el-button
        type="text"
        icon="el-icon-menu"
        class="toggle-sidebar-btn"
        @click="toggleSidebar"
      />
    </div>
    
    <div class="nav-center">
      <el-breadcrumb separator="/" :to="{ path: '/' }">
        <el-breadcrumb-item :to="{ path: '/' }">首页</el-breadcrumb-item>
        <el-breadcrumb-item v-for="(item, index) in breadcrumbs" :key="index" :to="item.path">
          {{ item.name }}
        </el-breadcrumb-item>
      </el-breadcrumb>
    </div>
    
    <div class="nav-right">
      <!-- 搜索框 -->
      <el-input
        v-model="searchQuery"
        placeholder="搜索..."
        class="search-input"
        clearable
        @keyup.enter="handleSearch"
      >
        <template #prefix>
          <el-icon><el-icon-search /></el-icon>
        </template>
      </el-input>
      
      <!-- 消息通知 -->
      <el-dropdown trigger="click" class="notification-dropdown">
        <el-badge :value="unreadNotifications" class="notification-badge">
          <el-button type="text" icon="el-icon-bell" class="nav-icon-btn" />
        </el-badge>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item disabled class="notification-header">
              通知
            </el-dropdown-item>
            <el-dropdown-item v-if="notifications.length === 0" class="no-notifications">
              暂无通知
            </el-dropdown-item>
            <el-dropdown-item
              v-for="notification in notifications"
              :key="notification.id"
              class="notification-item"
              @click="markAsRead(notification.id)"
            >
              <div class="notification-content">
                <div class="notification-title">{{ notification.title }}</div>
                <div class="notification-time">{{ formatTime(notification.time) }}</div>
              </div>
              <el-tag size="small" :type="getNotificationType(notification.type)">
                {{ notification.type }}
              </el-tag>
            </el-dropdown-item>
            <el-dropdown-item divided class="notification-footer">
              <el-button type="text" size="small" @click.stop="viewAllNotifications">
                查看全部
              </el-button>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      
      <!-- 用户头像 -->
      <el-dropdown trigger="click" class="user-dropdown">
        <div class="user-info">
          <el-avatar :size="36" :src="userAvatar">
            {{ userInitial }}
          </el-avatar>
          <span class="user-name" v-if="userInfo">{{ userInfo.username }}</span>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item @click="goToProfile">
              <el-icon><el-icon-user /></el-icon>
              <span>个人资料</span>
            </el-dropdown-item>
            <el-dropdown-item @click="goToSettings">
              <el-icon><el-icon-setting /></el-icon>
              <span>账户设置</span>
            </el-dropdown-item>
            <el-dropdown-item divided @click="handleLogout">
              <el-icon><el-icon-switch-button /></el-icon>
              <span>退出登录</span>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useStore } from 'vuex'

export default {
  name: 'TopNav',
  setup() {
    const route = useRoute()
    const router = useRouter()
    const store = useStore()
    
    const searchQuery = ref('')
    const notifications = ref([
      { id: 1, title: '有新的模型部署完成', type: 'success', time: new Date().toISOString(), read: false },
      { id: 2, title: '视频流连接断开', type: 'error', time: new Date().toISOString(), read: false },
      { id: 3, title: '系统资源使用率超过80%', type: 'warning', time: new Date().toISOString(), read: true }
    ])
    
    // 计算未读通知数
    const unreadNotifications = computed(() => {
      return notifications.value.filter(n => !n.read).length
    })
    
    // 获取面包屑
    const breadcrumbs = computed(() => {
      const matchedRoutes = route.matched.slice(1)
      return matchedRoutes.map(route => ({
        name: route.meta.title || route.name,
        path: route.path
      }))
    })
    
    // 获取用户信息
    const userInfo = computed(() => {
      return store.state.userInfo
    })
    
    // 用户头像
    const userAvatar = computed(() => {
      return userInfo.value?.avatar || ''
    })
    
    // 用户首字母
    const userInitial = computed(() => {
      return userInfo.value?.username?.[0]?.toUpperCase() || 'U'
    })
    
    // 切换侧边栏
    const toggleSidebar = () => {
      store.commit('toggleSidebar')
    }
    
    // 处理搜索
    const handleSearch = () => {
      console.log('搜索:', searchQuery.value)
      // 实现搜索逻辑
    }
    
    // 标记通知为已读
    const markAsRead = (id) => {
      const notification = notifications.value.find(n => n.id === id)
      if (notification) {
        notification.read = true
      }
    }
    
    // 查看所有通知
    const viewAllNotifications = () => {
      router.push('/alerts')
    }
    
    // 获取通知类型对应的颜色
    const getNotificationType = (type) => {
      const typeMap = {
        success: 'success',
        error: 'danger',
        warning: 'warning',
        info: 'info'
      }
      return typeMap[type] || 'info'
    }
    
    // 格式化时间
    const formatTime = (timeStr) => {
      const date = new Date(timeStr)
      const now = new Date()
      const diff = now - date
      
      if (diff < 60000) {
        return '刚刚'
      } else if (diff < 3600000) {
        return Math.floor(diff / 60000) + '分钟前'
      } else if (diff < 86400000) {
        return Math.floor(diff / 3600000) + '小时前'
      } else {
        return Math.floor(diff / 86400000) + '天前'
      }
    }
    
    // 前往个人资料
    const goToProfile = () => {
      // 实现前往个人资料页面逻辑
      console.log('前往个人资料')
    }
    
    // 前往账户设置
    const goToSettings = () => {
      // 实现前往账户设置页面逻辑
      console.log('前往账户设置')
    }
    
    // 退出登录
    const handleLogout = async () => {
      await store.dispatch('logout')
      router.push('/login')
    }
    
    return {
      searchQuery,
      notifications,
      unreadNotifications,
      breadcrumbs,
      userInfo,
      userAvatar,
      userInitial,
      toggleSidebar,
      handleSearch,
      markAsRead,
      viewAllNotifications,
      getNotificationType,
      formatTime,
      goToProfile,
      goToSettings,
      handleLogout
    }
  }
}
</script>

<style scoped>
.top-nav {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  background-color: #fff;
  border-bottom: 1px solid #e6e6e6;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.nav-left {
  display: flex;
  align-items: center;
}

.toggle-sidebar-btn {
  font-size: 20px;
  color: #606266;
}

.toggle-sidebar-btn:hover {
  color: #409EFF;
}

.nav-center {
  flex: 1;
  margin: 0 40px;
}

.nav-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.search-input {
  width: 200px;
}

.notification-dropdown {
  position: relative;
}

.notification-badge {
  cursor: pointer;
}

.nav-icon-btn {
  font-size: 20px;
  color: #606266;
}

.nav-icon-btn:hover {
  color: #409EFF;
}

.user-dropdown {
  cursor: pointer;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.user-name {
  color: #303133;
  font-size: 14px;
}

/* 通知下拉菜单样式 */
.notification-header {
  font-weight: bold;
  text-align: center;
  padding: 10px 0;
}

.no-notifications {
  text-align: center;
  color: #909399;
  padding: 20px 0;
}

.notification-item {
  padding: 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: pointer;
}

.notification-item:hover {
  background-color: #f5f7fa;
}

.notification-content {
  flex: 1;
}

.notification-title {
  font-weight: 500;
  color: #303133;
  margin-bottom: 4px;
}

.notification-time {
  font-size: 12px;
  color: #909399;
}

.notification-footer {
  display: flex;
  justify-content: center;
  padding: 8px 0;
}
</style>