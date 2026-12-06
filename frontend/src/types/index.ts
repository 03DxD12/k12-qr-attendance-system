export type UserRole =
  | 'SUPER_ADMIN'
  | 'SCHOOL_ADMIN'
  | 'TEACHER'
  | 'ATTENDANCE_PERSONNEL'
  | 'STUDENT'
  | 'PARENT_GUARDIAN'

export type AccountStatus = 'PENDING' | 'ACTIVE' | 'SUSPENDED' | 'REJECTED'

export interface UserMe {
  id: number
  username: string
  email: string
  role: UserRole
  status: AccountStatus
  full_name?: string | null
  is_adviser?: boolean
  student_id?: number | null
  teacher_id?: number | null
  parent_id?: number | null
}

