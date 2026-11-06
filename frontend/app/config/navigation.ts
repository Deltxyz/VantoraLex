// app/config/navigation.ts
export interface NavItem {
  label: string
  icon?: string
  to?: string
  roles: string[] | null
  children?: NavItem[]
}

export const NAV_ITEMS: NavItem[][] = [
  [
    {
      label: 'Home',
      icon: 'i-lucide-house',
      to: '/',
      roles: ["usuario", "administrador"]
    },
    {
      label: 'Cuentas',
      icon: 'i-lucide-credit-card',
      to: '/cuenta',
      roles: null
    },
    {
      label: 'Movimientos',
      icon: 'i-lucide-arrow-left-right',
      to: '/movimientos',
      roles: null
    }, 
  ],
  [
    {
      label: 'Gestión de Usuarios',
      icon: 'i-lucide-users',
      to: '/admin/usuarios',
      roles: ['administrador']
    }    
  ],
]

