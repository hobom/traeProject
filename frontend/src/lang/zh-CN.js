const zh_CN = {
  // 通用
  common: {
    search: '搜索',
    reset: '重置',
    save: '保存',
    delete: '删除',
    edit: '编辑',
    view: '查看',
    add: '添加',
    cancel: '取消',
    confirm: '确认',
    submit: '提交',
    back: '返回',
    create: '创建',
    update: '更新',
    status: '状态',
    name: '名称',
    description: '描述',
    type: '类型',
    value: '值',
    operation: '操作',
    actions: '操作',
    success: '成功',
    error: '错误',
    warning: '警告',
    info: '提示',
    loading: '加载中...',
    confirmDelete: '确认删除？',
    noData: '暂无数据',
    errorFetchingData: '获取数据失败',
    pleaseSelect: '请选择',
    pleaseInput: '请输入',
    pleaseUpload: '请上传',
    all: '全部',
    yes: '是',
    no: '否'
  },
  
  // 导航栏
  navbar: {
    dashboard: '控制台',
    model: '模型管理',
    stream: '视频流管理',
    task: '任务管理',
    inferenceResults: '推理结果',
    logout: '退出登录',
    profile: '个人设置',
    help: '帮助'
  },
  
  // 侧边栏
  sidebar: {
    dashboard: '控制台',
    model: '模型管理',
    modelList: '模型列表',
    modelUpload: '上传模型',
    stream: '视频流管理',
    streamList: '视频流列表',
    streamAdd: '添加视频流',
    task: '任务管理',
    taskList: '任务列表',
    taskCreate: '创建任务',
    inferenceResults: '推理结果',
    inferenceResultsList: '结果列表',
    system: '系统设置',
    user: '用户管理'
  },
  
  // 登录
  login: {
    title: '用户登录',
    username: '用户名',
    password: '密码',
    login: '登录',
    rememberMe: '记住我',
    forgotPassword: '忘记密码？',
    noAccount: '没有账号？',
    registerNow: '立即注册',
    invalidCredentials: '用户名或密码错误'
  },
  
  // 控制台
  dashboard: {
    title: '控制台',
    welcome: '欢迎回来',
    overview: '概览',
    activeTasks: '活跃任务',
    availableModels: '可用模型',
    onlineStreams: '在线视频流',
    recentTasks: '最近任务',
    taskStatistics: '任务统计',
    modelUsage: '模型使用情况',
    systemStatus: '系统状态',
    cpuUsage: 'CPU使用率',
    memoryUsage: '内存使用率',
    gpuUsage: 'GPU使用率',
    diskUsage: '磁盘使用率',
    recentInferenceResults: '最近推理结果'
  },
  
  // 推理结果
  inferenceResults: {
    title: '推理结果',
    subtitle: '管理和查看AI推理任务的执行结果',
    searchPlaceholder: '搜索推理ID、任务ID或状态...',
    statusFilter: '状态筛选',
    levelFilter: '级别筛选',
    typeFilter: '类型筛选',
    table: {
      id: '推理ID',
      taskId: '任务ID',
      status: '状态',
      level: '级别',
      type: '类型',
      startTime: '开始时间',
      endTime: '结束时间',
      duration: '耗时',
      actions: '操作'
    },
    status: {
      SUCCESS: '成功',
      FAILED: '失败',
      PROCESSING: '处理中'
    },
    level: {
      INFO: '信息',
      WARNING: '警告',
      ERROR: '错误'
    },
    type: {
      OBJECT_DETECTION: '目标检测',
      IMAGE_CLASSIFICATION: '图像分类',
      TEXT_RECOGNITION: '文本识别',
      FACE_RECOGNITION: '人脸识别',
      CUSTOM: '自定义'
    },
    actions: {
      viewDetails: '查看详情',
      export: '导出结果',
      delete: '删除',
      batchDelete: '批量删除',
      refresh: '刷新',
      download: '下载'
    },
    detailDialog: {
      title: '推理结果详情',
      basicInfo: '基本信息',
      inputInfo: '输入信息',
      outputInfo: '输出信息',
      metrics: '性能指标',
      logs: '日志信息'
    },
    detail: {
      inferenceId: '推理ID',
      taskId: '任务ID',
      taskName: '任务名称',
      status: '状态',
      level: '级别',
      type: '类型',
      model: '模型名称',
      confidence: '置信度',
      startTime: '开始时间',
      endTime: '结束时间',
      duration: '耗时(秒)',
      inputSource: '输入源',
      inputSize: '输入大小',
      outputPath: '输出路径',
      outputSize: '输出大小',
      fps: '帧率',
      throughput: '吞吐量',
      latency: '延迟(ms)',
      accuracy: '准确率',
      precision: '精确率',
      recall: '召回率',
      f1Score: 'F1分数',
      errorMessage: '错误信息',
      stackTrace: '堆栈跟踪'
    },
    messages: {
      deleteSuccess: '删除成功',
      batchDeleteSuccess: '批量删除成功',
      exportSuccess: '导出成功',
      fetchFailed: '获取推理结果失败',
      confirmDelete: '确定要删除选中的推理结果吗？',
      noSelection: '请选择要操作的推理结果'
    },
    stats: {
      total: '总数',
      success: '成功',
      failed: '失败',
      processing: '处理中'
    },
    pagination: {
      total: '共 {total} 条记录',
      perPage: '每页 {size} 条'
    },
    errors: {
      loadFailed: '加载失败，请重试',
      networkError: '网络错误，请检查连接',
      dataError: '数据格式错误'
    }
  },

  // 告警列表页面翻译
  alerts: {
    title: '告警列表',
    subtitle: '查看和管理系统产生的告警信息',
    searchPlaceholder: '搜索告警ID、规则名称或消息...',
    statusFilter: '状态筛选',
    levelFilter: '级别筛选',
    timeRangeFilter: '时间范围筛选',
    table: {
      id: '告警ID',
      ruleName: '规则名称',
      level: '级别',
      status: '状态',
      message: '告警消息',
      createdAt: '创建时间',
      updatedAt: '更新时间',
      actions: '操作'
    },
    status: {
      ACTIVE: '活动',
      RESOLVED: '已解决',
      DISMISSED: '已忽略'
    },
    level: {
      HIGH: '高',
      MEDIUM: '中',
      LOW: '低'
    },
    actions: {
      viewDetails: '查看详情',
      resolve: '标记为已解决',
      dismiss: '忽略',
      refresh: '刷新',
      export: '导出'
    },
    detailDialog: {
      title: '告警详情',
      basicInfo: '基本信息',
      sourceData: '源数据',
      notificationHistory: '通知历史'
    },
    detail: {
      alertId: '告警ID',
      ruleName: '规则名称',
      ruleId: '规则ID',
      level: '级别',
      status: '状态',
      message: '告警消息',
      sourceData: '源数据',
      createdAt: '创建时间',
      updatedAt: '更新时间',
      resolvedAt: '解决时间',
      resolvedBy: '解决人',
      dismissedAt: '忽略时间',
      dismissedBy: '忽略人'
    },
    messages: {
      resolveSuccess: '已标记为已解决',
      dismissSuccess: '已忽略告警',
      fetchFailed: '获取告警列表失败',
      confirmResolve: '确定要将此告警标记为已解决吗？',
      confirmDismiss: '确定要忽略此告警吗？',
      exportSuccess: '导出成功'
    },
    stats: {
      total: '总数',
      active: '活动',
      resolved: '已解决',
      dismissed: '已忽略',
      high: '高',
      medium: '中',
      low: '低'
    },
    pagination: {
      total: '共 {total} 条记录',
      perPage: '每页 {size} 条'
    }
  },

  // 告警规则页面翻译
  alertRules: {
    title: '告警规则',
    subtitle: '配置和管理系统告警规则',
    searchPlaceholder: '搜索规则名称、ID或描述...',
    levelFilter: '级别筛选',
    statusFilter: '状态筛选',
    typeFilter: '类型筛选',
    table: {
      id: '规则ID',
      name: '规则名称',
      description: '描述',
      type: '类型',
      level: '级别',
      status: '状态',
      createdAt: '创建时间',
      actions: '操作'
    },
    level: {
      HIGH: '高',
      MEDIUM: '中',
      LOW: '低'
    },
    status: {
      ENABLED: '启用',
      DISABLED: '禁用'
    },
    types: {
      TASK_RUNTIME: '任务运行时间',
      TASK_FAILURE: '任务失败',
      SYSTEM_RESOURCE: '系统资源',
      CUSTOM_EXPRESSION: '自定义表达式'
    },
    actions: {
      createRule: '创建规则',
      edit: '编辑',
      viewDetails: '查看详情',
      test: '测试',
      delete: '删除',
      notificationSettings: '通知设置'
    },
    createDialog: {
      title: '创建告警规则'
    },
    editDialog: {
      title: '编辑告警规则'
    },
    detailDialog: {
      title: '告警规则详情'
    },
    detail: {
      id: '规则ID',
      name: '规则名称',
      description: '描述',
      type: '类型',
      level: '级别',
      configuration: '配置',
      notificationMethods: '通知方式',
      recipients: '接收人',
      throttling: '告警节流',
      enabled: '状态',
      createdAt: '创建时间',
      updatedAt: '更新时间'
    },
    form: {
      name: '规则名称',
      namePlaceholder: '请输入规则名称',
      description: '规则描述',
      descriptionPlaceholder: '请输入规则描述',
      type: '规则类型',
      typePlaceholder: '请选择规则类型',
      level: '告警级别',
      levelPlaceholder: '请选择告警级别',
      configuration: '规则配置',
      maxRuntime: '最大运行时间',
      hours: '小时',
      failureThreshold: '失败阈值',
      failures: '次',
      timeWindow: '时间窗口',
      minutes: '分钟',
      resourceType: '资源类型',
      threshold: '阈值',
      duration: '持续时间',
      expression: '表达式',
      expressionPlaceholder: '请输入自定义表达式，如：cpu_usage > 90 && duration > 300',
      expressionHelp: '支持比较运算符(>、<、>=、<=、==、!=)和逻辑运算符(&&、||)，可使用的变量：cpu_usage, memory_usage, disk_usage, task_runtime, failure_count等',
      notificationMethods: '通知方式',
      recipients: '接收人',
      recipientsPlaceholder: '多个接收人用逗号分隔',
      recipientsHelp: '根据不同通知方式输入相应格式：邮箱格式(xxx@example.com)，手机号(13800138000)',
      throttling: '告警节流时间',
      throttlingHelp: '设置为0表示不节流，单位：分钟',
      enabled: '是否启用',
      smtpServer: 'SMTP服务器',
      smtpPort: 'SMTP端口',
      useSSL: '使用SSL',
      username: '用户名',
      password: '密码',
      fromAddress: '发件人地址',
      apiKey: 'API Key',
      apiSecret: 'API Secret',
      templateId: '模板ID',
      webhookUrl: 'Webhook URL',
      webhookSecret: 'Webhook Secret'
    },
    formErrors: {
      nameRequired: '请输入规则名称',
      nameTooLong: '规则名称不能超过100个字符',
      typeRequired: '请选择规则类型',
      levelRequired: '请选择告警级别',
      methodsRequired: '请选择通知方式',
      recipientsRequired: '请输入接收人',
      smtpServerRequired: '请输入SMTP服务器',
      smtpPortRequired: '请输入SMTP端口',
      usernameRequired: '请输入用户名',
      passwordRequired: '请输入密码',
      fromAddressRequired: '请输入发件人地址',
      invalidEmail: '请输入有效的邮箱地址'
    },
    notificationMethods: {
      EMAIL: '邮件',
      SMS: '短信',
      WEBHOOK: 'Webhook',
      WECHAT: '微信',
      DINGDING: '钉钉'
    },
    notificationSettings: {
      title: '通知设置',
      enabled: '启用',
      smtpServer: 'SMTP服务器',
      smtpPort: 'SMTP端口',
      useSSL: '使用SSL',
      username: '用户名',
      password: '密码',
      fromAddress: '发件人地址',
      apiKey: 'API Key',
      apiSecret: 'API Secret',
      templateId: '模板ID',
      webhookUrl: 'Webhook URL',
      webhookSecret: 'Webhook Secret'
    },
    testResult: {
      title: '测试结果',
      success: '规则测试成功！'
    },
    messages: {
      createSuccess: '规则创建成功',
      updateSuccess: '规则更新成功',
      deleteSuccess: '规则删除成功',
      enabledSuccess: '规则已启用',
      disabledSuccess: '规则已禁用',
      testSuccess: '规则测试成功',
      testFailed: '规则测试失败',
      settingsSaved: '通知设置已保存'
    },
    confirm: {
      delete: '确定要删除此告警规则吗？'
    }
  },

  userManagement: {
    title: '用户管理',
    subtitle: '管理系统用户和权限',
    username: '用户名',
    email: '邮箱',
    fullName: '姓名',
    role: '角色',
    status: '状态',
    lastLogin: '最后登录',
    createdAt: '创建时间',
    searchPlaceholder: '搜索用户名或邮箱',
    roleFilter: '按角色筛选',
    statusFilter: '按状态筛选',
    createUser: '创建用户',
    editUser: '编辑用户',
    deleteUser: '删除用户',
    addUser: '添加用户',
    deleteSelected: '删除选中',
    exportUsers: '导出用户',
    edit: '编辑',
    delete: '删除',
    toggleStatus: '切换状态',
    apiKeys: 'API密钥',
    manageApiKeys: 'API密钥管理',
    createApiKey: '创建API密钥',
    apiKeyName: '密钥名称',
    apiKey: 'API密钥',
    roles: {
      super_admin: '超级管理员',
      admin: '管理员',
      operator: '操作员',
      viewer: '查看者'
    },
    status: {
      active: '活跃',
      inactive: '禁用'
    },
    messages: {
      loadFailed: '获取用户列表失败',
      createSuccess: '用户创建成功',
      updateSuccess: '用户更新成功',
      deleteSuccess: '用户删除成功',
      activated: '用户已激活',
      deactivated: '用户已停用',
      confirmDelete: '确定要删除该用户吗？'
    },
    apiKeys: {
      title: 'API密钥管理',
      create: '创建API密钥',
      name: '密钥名称',
      status: '状态',
      createdAt: '创建时间',
      lastUsed: '最后使用',
      loadFailed: '获取API密钥列表失败',
      created: 'API密钥创建成功',
      deleted: 'API密钥删除成功',
      confirmDelete: '确定要删除该API密钥吗？',
      confirmDeleteApiKey: '确定要删除API密钥',
      apiKeyCreateSuccess: '创建API密钥成功',
      apiKeyDeleteSuccess: '删除API密钥成功',
      apiKeyLoadError: '加载API密钥失败'
    },
    confirmDelete: '确定要删除此用户吗？',
    confirmDeleteSelected: '确定要删除选中的用户吗？',
    toggleStatusSuccess: '状态更新成功'
  }
}

export default zh_CN