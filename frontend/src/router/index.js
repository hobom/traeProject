import { createRouter, createWebHistory } from 'vue-router'

// 路由懒加载
const Login = () => import('@/views/Login.vue')
const Dashboard = () => import('@/views/Dashboard.vue')
const ModelManagement = () => import('@/views/ModelManagement.vue')
const StreamManagement = () => import('@/views/StreamManagement.vue')
const TaskManagement = () => import('@/views/TaskManagement.vue')
const AlertList = () => import('@/views/AlertList.vue')
const AlertRules = () => import('@/views/AlertRules.vue')
const UserManagement = () => import('@/views/UserManagement.vue')
const SystemSettings = () => import('@/views/SystemSettings.vue')
const NotFound = () => import('@/views/NotFound.vue')
const InferenceResults = () => import('@/views/InferenceResults.vue')

// 路由配置
const routes = [
  {
    path: '/login',
    name: 'Login',
    component: Login,
    meta: {
      title: '登录',
      requiresAuth: false
    }
  },
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: Dashboard,
    meta: {
      title: '控制台',
      requiresAuth: true,
      icon: 'el-icon-data-line'
    }
  },
  {
    path: '/models',
    name: 'ModelManagement',
    component: ModelManagement,
    meta: {
      title: '模型管理',
      requiresAuth: true,
      icon: 'el-icon-s-operation'
    }
  },
  {
    path: '/streams',
    name: 'StreamManagement',
    component: StreamManagement,
    meta: {
      title: '视频流管理',
      requiresAuth: true,
      icon: 'el-icon-video-camera'
    }
  },
  {
    path: '/tasks',
    name: 'TaskManagement',
    component: TaskManagement,
    meta: {
      title: '任务管理',
      requiresAuth: true,
      icon: 'el-icon-document'
    }
  },
  {
    path: '/alerts',
    name: 'AlertManagement',
    meta: {
      title: '告警管理',
      requiresAuth: true,
      icon: 'el-icon-warning'
    },
    redirect: '/alerts/list',
    children: [
      {
        path: 'list',
        name: 'AlertList',
        component: AlertList,
        meta: {
          title: '告警列表',
          requiresAuth: true
        }
      },
      {
        path: 'rules',
        name: 'AlertRules',
        component: AlertRules,
        meta: {
          title: '告警规则',
          requiresAuth: true
        }
      }
    ]
  },
  {
      path: '/users',
      name: 'UserManagement',
      component: UserManagement,
      meta: {
        title: '用户管理',
        requiresAuth: true,
        isAdmin: true,
        icon: 'el-icon-user',
        roles: ['super_admin', 'admin']
      }
    },
  {
    path: '/system',
    name: 'SystemSettings',
    component: SystemSettings,
    meta: {
      title: '系统设置',
      requiresAuth: true,
      isAdmin: true,
      icon: 'el-icon-setting'
    }
  },
  {
    path: '/inference-results',
    name: 'InferenceResults',
    component: InferenceResults,
    meta: {
      title: '推理结果',
      requiresAuth: true,
      icon: 'el-icon-data-analysis'
    }
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: NotFound,
    meta: {
      title: '页面不存在',
      requiresAuth: false
    }
  }
]

// 创建路由实例
const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  // 设置页面标题
  document.title = to.meta.title ? `${to.meta.title} - Trae AI` : 'Trae AI'
  
  // 检查是否需要登录
  const token = localStorage.getItem('token')
  
  if (to.meta.requiresAuth && !token) {
    // 需要登录但未登录，重定向到登录页
    return next('/login')
  }
  
  // 检查是否需要管理员权限
  if (to.meta.isAdmin) {
    const userInfo = localStorage.getItem('userInfo')
    if (userInfo) {
      const user = JSON.parse(userInfo)
      if (!user.is_admin) {
        // 不是管理员，重定向到控制台
        return next('/dashboard')
      }
    }
  }
  
  // 已登录用户访问登录页，重定向到控制台
  if (to.path === '/login' && token) {
    return next('/dashboard')
  }
  
  next()
})

export default router