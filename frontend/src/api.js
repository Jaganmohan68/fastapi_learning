const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '')

async function readJsonResponse(response) {
  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    const message =
      typeof data.detail === 'string'
        ? data.detail
        : Array.isArray(data.detail)
          ? data.detail.map((issue) => issue.msg).join(' ')
        : `The API request failed with status ${response.status}.`
    throw new Error(message)
  }

  return data
}

export async function loginToApi(email, password) {
  const formData = new URLSearchParams()
  formData.set('username', email)
  formData.set('password', password)

  const response = await fetch(`${API_BASE_URL}/auth/token`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
    },
    body: formData,
  })

  return readJsonResponse(response)
}

export async function registerAdminAccount(email, password) {
  const response = await fetch(`${API_BASE_URL}/auth/register`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ email, password, role: 'admin' }),
  })

  return readJsonResponse(response)
}

export async function getCurrentUser(accessToken) {
  const response = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  })

  return readJsonResponse(response)
}

export async function getEmployees(
  accessToken,
  page = 1,
  pageSize = 3,
  search = '',
) {
  const query = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  })
  if (search.trim()) {
    query.set('search', search.trim())
  }
  const response = await fetch(`${API_BASE_URL}/employees?${query}`, {
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  })

  return readJsonResponse(response)
}

export async function createEmployee(accessToken, employeeData) {
  const response = await fetch(`${API_BASE_URL}/employees`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${accessToken}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(employeeData),
  })

  return readJsonResponse(response)
}

export async function updateEmployee(accessToken, employeeId, employeeData) {
  const response = await fetch(`${API_BASE_URL}/employees/${employeeId}`, {
    method: 'PUT',
    headers: {
      Authorization: `Bearer ${accessToken}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(employeeData),
  })

  return readJsonResponse(response)
}

export async function deleteEmployee(accessToken, employeeId) {
  const response = await fetch(`${API_BASE_URL}/employees/${employeeId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${accessToken}` },
  })

  return readJsonResponse(response)
}

export async function uploadEmployeePhoto(accessToken, file) {
  const formData = new FormData()
  formData.append('file', file)

  const response = await fetch(`${API_BASE_URL}/files/upload`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${accessToken}` },
    body: formData,
  })

  return readJsonResponse(response)
}

export async function getEmployeePhoto(accessToken, fileId) {
  const response = await fetch(`${API_BASE_URL}/files/${fileId}/preview`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  })

  if (!response.ok) {
    throw new Error(`Could not load employee photo (${response.status}).`)
  }
  return response.blob()
}

export async function setEmployeePhoto(accessToken, employeeId, fileId) {
  const query = new URLSearchParams({ photo_file_id: String(fileId) })
  const response = await fetch(
    `${API_BASE_URL}/employees/${employeeId}/profile-photo?${query}`,
    {
      method: 'PUT',
      headers: { Authorization: `Bearer ${accessToken}` },
    },
  )

  return readJsonResponse(response)
}
