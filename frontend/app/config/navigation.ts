// app/config/navigation.ts
export interface NavItem {
  label: string
  icon?: string
  to?: string
  roles: string[] | null
  /** Solo visible para el operador de plataforma (PLATFORM_ADMIN_USERNAMES). */
  platformOnly?: boolean
  children?: NavItem[]
}

export const NAV_ITEMS: NavItem[][] = [
  [
    {
      label: 'Inicio',
      icon: 'i-lucide-house',
      to: '/home',
      roles: ['administrador', 'abogado', 'asistente']
    },
    {
      label: 'Clientes',
      icon: 'i-lucide-contact-round',
      to: '/clientes',
      roles: ['administrador', 'abogado', 'asistente']
    },
    {
      label: 'Expedientes',
      icon: 'i-lucide-folder-open',
      to: '/expedientes',
      roles: ['administrador', 'abogado', 'asistente']
    },
    {
      label: 'Plazos fatales',
      icon: 'i-lucide-alarm-clock',
      to: '/plazos',
      roles: ['administrador', 'abogado', 'asistente']
    },
    {
      label: 'Honorarios',
      icon: 'i-lucide-wallet',
      to: '/honorarios',
      roles: ['administrador', 'abogado', 'asistente']
    },
    {
      label: 'Buzón SINOE',
      icon: 'i-lucide-inbox',
      to: '/buzon',
      roles: ['administrador', 'abogado', 'asistente']
    },
    // {
    //   label: 'Plantillas',
    //   icon: 'i-lucide-file-text',
    //   to: '/plantillas',
    //   roles: ['administrador', 'abogado', 'asistente']
    // },
    {
      label: 'Calendario',
      icon: 'i-lucide-calendar-days',
      to: '/calendario',
      roles: ['administrador', 'abogado', 'asistente']
    }
  ],
  [
    {
      label: 'Gestión de Usuarios',
      icon: 'i-lucide-users',
      to: '/admin/usuarios',
      roles: ['administrador']
    },
    {
      label: 'Auditoría',
      icon: 'i-lucide-scroll-text',
      to: '/admin/auditoria',
      roles: ['administrador']
    },
    {
      label: 'Suscripción',
      icon: 'i-lucide-credit-card',
      to: '/suscripcion',
      roles: ['administrador']
    },
    {
      label: 'Plataforma',
      icon: 'i-lucide-building-2',
      to: '/admin/plataforma',
      roles: ['administrador'],
      platformOnly: true
    }
  ]
]
