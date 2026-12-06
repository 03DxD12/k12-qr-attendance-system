import type { UserMe } from '@/types'

const DEMO_USERS: Record<string, { password: string; user: UserMe }> = {
  admin: {
    password: 'AdminPass123!',
    user: {
      id: 1,
      username: 'admin',
      email: 'admin@school.edu.ph',
      role: 'SUPER_ADMIN',
      status: 'ACTIVE',
      full_name: 'Demo Super Administrator',
    },
  },
  teacher_demo: {
    password: 'TeacherPass123!',
    user: {
      id: 2,
      username: 'teacher_demo',
      email: 'teacher.demo@school.edu.ph',
      role: 'TEACHER',
      status: 'ACTIVE',
      full_name: 'Demo Teacher (Ms. Reyes)',
      is_adviser: true,
      teacher_id: 1,
    },
  },
  gate_demo: {
    password: 'GatePass123!',
    user: {
      id: 3,
      username: 'gate_demo',
      email: 'gate.demo@school.edu.ph',
      role: 'ATTENDANCE_PERSONNEL',
      status: 'ACTIVE',
      full_name: 'Demo Gate Personnel',
    },
  },
  student_demo: {
    password: 'StudentPass123!',
    user: {
      id: 4,
      username: 'student_demo',
      email: 'student.demo@school.edu.ph',
      role: 'STUDENT',
      status: 'ACTIVE',
      full_name: 'Demo Student (Juan Dela Cruz)',
      student_id: 1,
    },
  },
  parent_demo: {
    password: 'ParentPass123!',
    user: {
      id: 5,
      username: 'parent_demo',
      email: 'parent.demo@home.ph',
      role: 'PARENT_GUARDIAN',
      status: 'ACTIVE',
      full_name: 'Demo Parent (Mrs. Dela Cruz)',
      parent_id: 1,
    },
  },
}

const SESSION_KEY = 'k12_pages_demo_user'

function currentDemoUser(): UserMe | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY)
    return raw ? (JSON.parse(raw) as UserMe) : null
  } catch {
    return null
  }
}

export function handlePagesDemoRequest<T>(path: string, options: RequestInit = {}): T {
  const method = (options.method || 'GET').toUpperCase()
  const body = options.body && typeof options.body === 'string' ? JSON.parse(options.body) : {}
  const today = new Date().toISOString().slice(0, 10)

  if (path === '/auth/login' && method === 'POST') {
    const key = String(body.username_or_email || '').trim()
    const match = DEMO_USERS[key]
    if (!match || match.password !== body.password) {
      throw new Error('Invalid demo credentials. Try admin / AdminPass123!')
    }
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(match.user))
    return { user: match.user, access_token: 'demo-preview' } as T
  }
  if (path === '/auth/logout' && method === 'POST') {
    sessionStorage.removeItem(SESSION_KEY)
    return { message: 'Logged out' } as T
  }
  if (path === '/auth/me') {
    const u = currentDemoUser()
    if (!u) throw new Error('Not authenticated')
    return u as T
  }
  if (path === '/school/catalog') {
    return {
      school_years: [{ id: 1, year_name: '2026-2027', is_active: true }],
      grade_levels: [
        { id: 7, grade_name: 'Grade 7' },
        { id: 10, grade_name: 'Grade 10' },
        { id: 12, grade_name: 'Grade 12' },
      ],
      sections: [
        { id: 1, grade_level_id: 10, section_name: 'Rizal' },
        { id: 2, grade_level_id: 10, section_name: 'Bonifacio' },
      ],
    } as T
  }
  if (path === '/reports/dashboard/admin') {
    return {
      total_students: 420,
      total_teachers: 24,
      total_sections: 14,
      total_classes: 56,
      present_today: 388,
      late_today: 18,
      absent_today: 10,
      excused_today: 4,
      attendance_percentage: 96.7,
      trend: [
        { date: 'Mon', present: 390, late: 15, absent: 15 },
        { date: 'Tue', present: 395, late: 12, absent: 13 },
        { date: 'Wed', present: 384, late: 20, absent: 16 },
        { date: 'Thu', present: 392, late: 14, absent: 14 },
        { date: 'Fri', present: 388, late: 18, absent: 10 },
      ],
    } as T
  }
  if (path === '/reports/dashboard/teacher') {
    return {
      assigned_classes_count: 3,
      enrolled_students_count: 38,
      recent_sessions: [
        { id: 1, section_name: 'Rizal', subject_name: 'Mathematics 10', attendance_date: today, status: 'OPEN' },
      ],
    } as T
  }
  if (path === '/reports/dashboard/student') {
    return {
      today: { status: 'PRESENT', time_in: `${today}T07:22:00+08:00`, time_out: null },
      attendance_percentage: 98.0,
      daily_history: [
        { id: 1, date: today, status: 'PRESENT', time_in: '07:22 AM', time_out: '04:15 PM' },
      ],
      classroom_history: [
        { id: 1, date: today, subject_name: 'Mathematics 10', section_name: 'Rizal', status: 'PRESENT' },
      ],
    } as T
  }
  if (path === '/qr/my-qr') {
    return {
      student_id: 1,
      student_number: '2026-0001',
      full_name: 'Demo Student (Juan Dela Cruz)',
      grade_level: 'Grade 10',
      section: 'Rizal',
      qr_status: 'ACTIVE',
    } as T
  }
  if (path === '/gate-attendance/today') {
    return {
      date: today,
      stats: { total_students: 420, present: 388, late: 18, absent: 10, incomplete: 4 },
      recent_events: [
        { id: 1, student_number: '2026-0001', full_name: 'Juan Dela Cruz', event_type: 'TIME_IN', server_timestamp: '07:22 AM' },
      ],
    } as T
  }
  if (path === '/gate-attendance/scan' && method === 'POST') {
    return {
      student_id: 1,
      student_number: '2026-0001',
      full_name: 'Demo Student (Juan Dela Cruz)',
      grade_level: 'Grade 10',
      section: 'Rizal',
      has_photo: false,
      event_type: body.event_type || 'TIME_IN',
      server_timestamp: new Date().toISOString(),
      calculated_status: 'PRESENT',
    } as T
  }
  if (path === '/admin/users') {
    return Object.values(DEMO_USERS).map((d) => d.user) as T
  }
  if (path === '/school/teacher-assignments') {
    return [
      { id: 1, section_id: 1, section_name: 'Rizal', grade_name: 'Grade 10', subject_id: 1, subject_code: 'MATH10', subject_name: 'Mathematics 10', school_year_id: 1 },
    ] as T
  }
  if (path === '/parent/children') {
    return [
      { student_id: 1, student_number: '2026-0001', full_name: 'Juan Dela Cruz', grade_level: 'Grade 10', section: 'Rizal', relationship_type: 'Mother', verification_status: 'VERIFIED' },
    ] as T
  }
  if (path.startsWith('/parent/children/') && path.endsWith('/attendance')) {
    return {
      student_name: 'Juan Dela Cruz',
      daily_history: [{ date: today, status: 'PRESENT', time_in: '07:22 AM', time_out: '04:15 PM' }],
      classroom_history: [{ date: today, subject_name: 'Mathematics 10', status: 'PRESENT' }],
    } as T
  }
  if (path === '/notifications/') {
    return [
      { id: 1, title: 'GitHub Pages Preview', message: 'Connected to static demo preview mode.', delivery_status: 'SENT', created_at: today, read_at: null },
    ] as T
  }
  return [] as unknown as T
}

