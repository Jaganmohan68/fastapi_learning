import { useEffect, useState } from 'react'
import {
  createEmployee,
  deleteEmployee,
  getEmployeePhoto,
  getCurrentUser,
  getEmployees,
  loginToApi,
  registerAdminAccount,
  setEmployeePhoto,
  updateEmployee,
  uploadEmployeePhoto,
} from './api'
import './App.css'

const emptyEmployeeForm = {
  name: '',
  department: '',
  salary: '',
  location: '',
  emp_email: '',
  phone_number: '',
  profile_photo_file_id: null,
  work_type: 'work_from_office',
}

function App() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')  
  const [authMode, setAuthMode] = useState('user')
  const [showAdminRegistration, setShowAdminRegistration] = useState(false)
  const [authNotice, setAuthNotice] = useState('')
  const [isRegisteringAdmin, setIsRegisteringAdmin] = useState(false)
  const [accessToken, setAccessToken] = useState('')
  const [userEmail, setUserEmail] = useState('')
  const [userRole, setUserRole] = useState('')
  const [directory, setDirectory] = useState(null)
  const [searchInput, setSearchInput] = useState('')
  const [activeSearch, setActiveSearch] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [isEmployeeFormOpen, setIsEmployeeFormOpen] = useState(false)
  const [employeeForm, setEmployeeForm] = useState(emptyEmployeeForm)
  const [editingEmployee, setEditingEmployee] = useState(null)
  const [isSavingEmployee, setIsSavingEmployee] = useState(false)
  const [deletingEmployeeId, setDeletingEmployeeId] = useState(null)
  const [employeeFormError, setEmployeeFormError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [employeePhotoFile, setEmployeePhotoFile] = useState(null)
  const [employeePhotoUrls, setEmployeePhotoUrls] = useState({})
  const [photoUploadEmployeeId, setPhotoUploadEmployeeId] = useState(null)

  useEffect(() => {
    let cancelled = false
    const objectUrls = []
    setEmployeePhotoUrls({})

    async function loadPhotos() {
      if (!accessToken || !directory?.items) return
      const photos = await Promise.all(
        directory.items.map(async (employee) => {
          if (!employee.profile_photo_file_id) return null
          try {
            const photoBlob = await getEmployeePhoto(
              accessToken,
              employee.profile_photo_file_id,
            )
            const photoUrl = URL.createObjectURL(photoBlob)
            objectUrls.push(photoUrl)
            return [employee.employee_id, photoUrl]
          } catch {
            return null
          }
        }),
      )

      if (cancelled) {
        objectUrls.forEach((photoUrl) => URL.revokeObjectURL(photoUrl))
        return
      }
      setEmployeePhotoUrls(Object.fromEntries(photos.filter(Boolean)))
    }

    loadPhotos()
    return () => {
      cancelled = true
      objectUrls.forEach((photoUrl) => URL.revokeObjectURL(photoUrl))
    }
  }, [accessToken, directory])

  async function handleLogin(event) {
    event.preventDefault()
    setIsLoading(true)
    setErrorMessage('')

    try {
      const tokenResponse = await loginToApi(email, password) // function calling
      const currentUser = await getCurrentUser(tokenResponse.access_token)

      if (authMode === 'admin' && currentUser.role !== 'admin') {
        throw new Error('This account is not an admin account. Choose User Login instead.')
      }
      if (authMode === 'user' && currentUser.role === 'admin') {
        throw new Error('This is an admin account. Choose Admin Login instead.')
      }

      const employeeResponse = await getEmployees(tokenResponse.access_token)

      setAccessToken(tokenResponse.access_token)
      setUserEmail(email)
      setUserRole(currentUser.role)
      setDirectory(employeeResponse)
      setPassword('')
      setAuthNotice('')
    } catch (error) {
      setErrorMessage(error.message || 'Could not connect to the API.')
    } finally {
      setIsLoading(false)
    }
  }

  async function handleAdminRegistration(event) {
    event.preventDefault()
    setIsRegisteringAdmin(true)
    setErrorMessage('')
    setAuthNotice('')

    try {
      await registerAdminAccount(email, password)
      setAuthMode('admin')
      setShowAdminRegistration(false)
      setPassword('')
      setAuthNotice('Admin account created. Sign in using Admin Login.')
    } catch (error) {
      setErrorMessage(error.message || 'Could not create the admin account.')
    } finally {
      setIsRegisteringAdmin(false)
    }
  }

  function selectAuthMode(mode) {
    setAuthMode(mode)
    setShowAdminRegistration(false)
    setPassword('')
    setErrorMessage('')
    setAuthNotice('')
  }

  async function loadPage(nextPage, searchTerm = activeSearch) {
    setIsLoading(true)
    setErrorMessage('')

    try {
      const employeeResponse = await getEmployees(
        accessToken,
        nextPage,
        5,
        searchTerm,
      )
      setDirectory(employeeResponse)
    } catch (error) {
      setErrorMessage(error.message || 'Could not load this page of employees.')
    } finally {
      setIsLoading(false)
    }
  }

  async function handleSearch(event) {
    event.preventDefault()
    const nextSearch = searchInput.trim()
    setActiveSearch(nextSearch)
    await loadPage(1, nextSearch)
  }

  async function clearSearch() {
    setSearchInput('')
    setActiveSearch('')
    await loadPage(1, '')
  }

  function updateEmployeeForm(event) {
    const { name, value } = event.target
    setEmployeeForm((currentForm) => ({
      ...currentForm,
      [name]: value,
    }))
  }

  async function handleSaveEmployee(event) {
    event.preventDefault()
    setIsSavingEmployee(true)
    setEmployeeFormError('')
    setSuccessMessage('')
    setErrorMessage('')

    const employeeData = {
      name: employeeForm.name,
      department: employeeForm.department,
      salary: Number(employeeForm.salary),
      location: employeeForm.location,
      emp_email: employeeForm.emp_email,
      phone_number: employeeForm.phone_number,
      work_type: employeeForm.work_type,
    }

    try {
      let savedEmployee
      if (editingEmployee) {
        savedEmployee = await updateEmployee(
          accessToken,
          editingEmployee.employee_id,
          employeeData,
        )
      } else {
        if (employeePhotoFile) {
          const uploadedPhoto = await uploadEmployeePhoto(accessToken, employeePhotoFile)
          employeeData.profile_photo_file_id = uploadedPhoto.file_id
        }
        savedEmployee = await createEmployee(accessToken, employeeData)
      }
      setSuccessMessage(
        editingEmployee
          ? `${savedEmployee.name}'s details were updated.`
          : `${savedEmployee.name} was added with employee ID ${savedEmployee.employee_id}.`,
      )
      setIsEmployeeFormOpen(false)
      setEditingEmployee(null)
      setEmployeeForm(emptyEmployeeForm)
      setEmployeePhotoFile(null)
      const nextSearch = savedEmployee.name
      setSearchInput(nextSearch)
      setActiveSearch(nextSearch)
      try {
        const updatedDirectory = await getEmployees(accessToken, 1, 5, nextSearch)
        setDirectory(updatedDirectory)
      } catch (refreshError) {
        setErrorMessage(
          `Employee was saved, but the list could not refresh: ${refreshError.message}`,
        )
      }
    } catch (error) {
      setEmployeeFormError(
        error.message || `Could not ${editingEmployee ? 'update' : 'add'} the employee.`,
      )
    } finally {
      setIsSavingEmployee(false)
    }
  }

  function startEditingEmployee(employee) {
    setEditingEmployee(employee)
    setEmployeeForm({
      name: employee.name ?? '',
      department: employee.department ?? '',
      salary: employee.salary ?? '',
      location: employee.location ?? '',
      emp_email: employee.emp_email ?? '',
      phone_number: employee.phone_number ?? '',
      profile_photo_file_id: employee.profile_photo_file_id ?? null,
      work_type: employee.work_type ?? 'work_from_office',
    })
    setEmployeePhotoFile(null)
    setEmployeeFormError('')
    setIsEmployeeFormOpen(true)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  async function handleDeleteEmployee(employee) {
    const confirmed = window.confirm(
      `Delete ${employee.name} (employee #${employee.employee_id})? This cannot be undone.`,
    )
    if (!confirmed) return

    setDeletingEmployeeId(employee.employee_id)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      await deleteEmployee(accessToken, employee.employee_id)
      setSuccessMessage(`${employee.name} was deleted.`)
      const nextPage = Math.min(
        directory.page,
        Math.max(1, Math.ceil((directory.total - 1) / directory.page_size)),
      )
      await loadPage(nextPage)
    } catch (error) {
      setErrorMessage(error.message || 'Could not delete this employee.')
    } finally {
      setDeletingEmployeeId(null)
    }
  }

  async function handleExistingEmployeePhoto(employee, file) {
    if (!file) return
    setPhotoUploadEmployeeId(employee.employee_id)
    setErrorMessage('')
    setSuccessMessage('')
    try {
      const uploadedPhoto = await uploadEmployeePhoto(accessToken, file)
      await setEmployeePhoto(accessToken, employee.employee_id, uploadedPhoto.file_id)
      setSuccessMessage(`Updated ${employee.name}'s profile photo.`)
      await loadPage(directory.page)
    } catch (error) {
      setErrorMessage(error.message || 'Could not update this profile photo.')
    } finally {
      setPhotoUploadEmployeeId(null)
    }
  }

  function handleLogout() {
    setAccessToken('')
    setDirectory(null)
    setSearchInput('')
    setActiveSearch('')
    setUserEmail('')
    setUserRole('')
    setPassword('')
    setAuthMode('user')
    setShowAdminRegistration(false)
    setAuthNotice('')
    setErrorMessage('')
    setIsEmployeeFormOpen(false)
    setEmployeeForm(emptyEmployeeForm)
    setEditingEmployee(null)
    setEmployeePhotoFile(null)
    setEmployeeFormError('')
    setSuccessMessage('')
  }

  const employees = directory?.items ?? []
  const totalPages = Math.max(directory?.total_pages ?? 0, 1)
  const remoteCount = employees.filter(
    (employee) => employee.work_type === 'remote',
  ).length
  const departmentCount = new Set(
    employees.map((employee) => employee.department),
  ).size

  return (
    <main className={userRole === 'admin' ? 'page-shell admin-dashboard' : 'page-shell user-dashboard'}>
      <header className="topbar">
        <a className="brand" href="#top" aria-label="Employee portal home">
          <span className="brand-mark">M</span>
          <span>Mohan workforce</span>
        </a>
        <div className="topbar-actions">
          {!accessToken ? (
            <nav className="auth-menu" aria-label="Choose sign-in type">
              <button
                className={authMode === 'user' ? 'auth-menu-button active' : 'auth-menu-button'}
                type="button"
                aria-pressed={authMode === 'user'}
                onClick={() => selectAuthMode('user')}
              >
                User Login
              </button>
              <button
                className={authMode === 'admin' ? 'auth-menu-button admin active' : 'auth-menu-button admin'}
                type="button"
                aria-pressed={authMode === 'admin'}
                onClick={() => selectAuthMode('admin')}
              >
                Admin Login
              </button>
            </nav>
          ) : (
            <span className={userRole === 'admin' ? 'role-pill role-pill-admin' : 'role-pill role-pill-user'}>
              {userRole === 'admin' ? 'ADMIN CONSOLE' : 'TEAM MEMBER'}
            </span>
          )}
          {accessToken && <span className="sample-badge">{userEmail}</span>}
          {accessToken && (
            <button className="logout-button" type="button" onClick={handleLogout}>
              Log out
            </button>
          )}
        </div>
      </header>

      <section className={`intro ${userRole === 'admin' ? 'intro-admin' : 'intro-user'}`} id="top">
        <div>
          <p className="eyebrow">{userRole === 'admin' ? 'ADMINISTRATION' : 'PEOPLE'}</p>
          <h1>{userRole === 'admin' ? 'Admin dashboard' : 'Employee directory'}</h1>
          <p className="intro-copy">
            {userRole === 'admin'
              ? 'Manage your employee records and review your team directory.'
              : 'A clear view of your team, departments, and work arrangements.'}
          </p>
        </div>
      </section>

      {!accessToken && (
        <section className="login-card" aria-labelledby="login-title">
          <div className="login-heading">
            <span className={authMode === 'admin' ? 'login-icon admin-icon' : 'login-icon'} aria-hidden="true">
              {authMode === 'admin' ? '✦' : '↗'}
            </span>
            <div>
              <h2 id="login-title">
                {showAdminRegistration
                  ? 'Create admin account'
                  : authMode === 'admin'
                    ? 'Welcome, administrator'
                    : 'Welcome back'}
              </h2>
              <p>
                {showAdminRegistration
                  ? 'Create an administrator account with your company email.'
                  : authMode === 'admin'
                    ? 'Sign in with your administrator credentials.'
                    : 'Sign in to view your employee directory.'}
              </p>
            </div>
          </div>

          {showAdminRegistration ? (
            <form className="login-form" onSubmit={handleAdminRegistration}>
              <label htmlFor="email">Admin company email</label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="admin@mohan.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />

              <label htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                placeholder="At least 8 characters"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />

              {errorMessage && <p className="error-message" role="alert">{errorMessage}</p>}
              {authNotice && <p className="auth-notice" role="status">{authNotice}</p>}

              <button className="login-button admin-login-button" type="submit" disabled={isRegisteringAdmin}>
                {isRegisteringAdmin ? 'Creating account…' : 'Create admin account'}
              </button>
              <button
                className="text-button"
                type="button"
                onClick={() => {
                  setShowAdminRegistration(false)
                  setPassword('')
                  setErrorMessage('')
                }}
              >
                Back to Admin Login
              </button>
            </form>
          ) : (
            <form className="login-form" onSubmit={handleLogin}>
              <label htmlFor="email">Company email</label>
              <input
                id="email"
                type="email"
                autoComplete="username"
                placeholder="you@mohan.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />

              <label htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />

              {errorMessage && <p className="error-message" role="alert">{errorMessage}</p>}
              {authNotice && <p className="auth-notice" role="status">{authNotice}</p>}

              <button
                className={authMode === 'admin' ? 'login-button admin-login-button' : 'login-button'}
                type="submit"
                disabled={isLoading}
              >
                {isLoading
                  ? 'Signing in…'
                  : authMode === 'admin'
                    ? 'Sign in to admin console'
                    : 'Sign in to employee directory'}
              </button>

              {authMode === 'admin' && (
                <button
                  className="text-button"
                  type="button"
                  onClick={() => {
                    setShowAdminRegistration(true)
                    setErrorMessage('')
                    setAuthNotice('')
                    setPassword('')
                  }}
                >
                  Create an admin account
                </button>
              )}
            </form>
          )}

          <p className="login-footnote">
            Passwords and access tokens are not saved in browser storage.
          </p>
        </section>
      )}

      {accessToken && directory && (
        <>
          <section className="summary-cards" aria-label="Employee summary">
            <article className="summary-card">
              <span className="summary-label">Total employees</span>
              <strong>{directory.total}</strong>
              <span className="summary-note">Records in your API</span>
            </article>
            <article className="summary-card">
              <span className="summary-label">Working remotely</span>
              <strong>{remoteCount}</strong>
              <span className="summary-note">On this page</span>
            </article>
            <article className="summary-card">
              <span className="summary-label">Departments</span>
              <strong>{departmentCount}</strong>
              <span className="summary-note">On this page</span>
            </article>
          </section>

          <section className="directory-card" aria-labelledby="directory-title">
            <div className="directory-heading">
              <div>
                <h2 id="directory-title">
                  {userRole === 'admin' ? 'Employee management' : 'Your team directory'}
                </h2>
                <p>
                  {activeSearch
                    ? `Results for “${activeSearch}” · page ${directory.page} of ${totalPages}`
                    : `Showing page ${directory.page} of ${totalPages}`}
                </p>
              </div>
              <div className="directory-actions">
                <span className="employee-count">{directory.total} records</span>
                {userRole === 'admin' && (
                  <button
                    className="add-button"
                    type="button"
                    onClick={() => {
                      if (isEmployeeFormOpen && !editingEmployee) {
                        setIsEmployeeFormOpen(false)
                        setEditingEmployee(null)
                        setEmployeeForm(emptyEmployeeForm)
                        setEmployeePhotoFile(null)
                      } else {
                        setEditingEmployee(null)
                        setEmployeeForm(emptyEmployeeForm)
                        setEmployeePhotoFile(null)
                        setIsEmployeeFormOpen(true)
                      }
                      setEmployeeFormError('')
                    }}
                  >
                    {isEmployeeFormOpen && !editingEmployee ? 'Close form' : '＋ Add employee'}
                  </button>
                )}
              </div>
            </div>

            {isEmployeeFormOpen && userRole === 'admin' && (
              <form className="employee-form" onSubmit={handleSaveEmployee}>
                <div className="form-title-row">
                  <div>
                    <h3>{editingEmployee ? `Edit ${editingEmployee.name}` : 'Add employee'}</h3>
                    <p>
                      {editingEmployee
                        ? `Updating employee #${editingEmployee.employee_id}.`
                        : 'PostgreSQL will assign the employee ID automatically.'}
                    </p>
                  </div>
                </div>

                <div className="employee-form-grid">
                  <label>
                    Name
                    <input
                      name="name"
                      type="text"
                      value={employeeForm.name}
                      onChange={updateEmployeeForm}
                      required
                    />
                  </label>
                  <label>
                    Department
                    <input
                      name="department"
                      type="text"
                      value={employeeForm.department}
                      onChange={updateEmployeeForm}
                      required
                    />
                  </label>
                  <label>
                    Salary
                    <input
                      name="salary"
                      type="number"
                      min="0"
                      step="1"
                      value={employeeForm.salary}
                      onChange={updateEmployeeForm}
                      required
                    />
                  </label>
                  <label>
                    Location
                    <input
                      name="location"
                      type="text"
                      value={employeeForm.location}
                      onChange={updateEmployeeForm}
                      required
                    />
                  </label>
                  <label>
                    Company email
                    <input
                      name="emp_email"
                      type="email"
                      placeholder="name@mohan.com"
                      value={employeeForm.emp_email}
                      onChange={updateEmployeeForm}
                      required
                    />
                  </label>
                  <label>
                    Indian mobile number
                    <input
                      name="phone_number"
                      type="tel"
                      placeholder="+919876543210"
                      maxLength="30"
                      value={employeeForm.phone_number}
                      onChange={updateEmployeeForm}
                      required
                    />
                  </label>
                  <label>
                    Work arrangement
                    <select
                      name="work_type"
                      value={employeeForm.work_type}
                      onChange={updateEmployeeForm}
                      required
                    >
                      <option value="work_from_office">Work from office</option>
                      <option value="remote">Remote</option>
                    </select>
                  </label>
                  {!editingEmployee && <label>
                    Profile photo (optional, JPG or PNG up to 5 MB)
                    <input
                      type="file"
                      accept="image/png,image/jpeg,.png,.jpg,.jpeg"
                      onChange={(event) => setEmployeePhotoFile(event.target.files?.[0] ?? null)}
                    />
                  </label>}
                </div>

                <p className="form-hint">
                  The API validates the @mohan.com email, Indian mobile number, non-negative salary, and unique employee ID, email, and phone.
                </p>
                {employeeFormError && (
                  <p className="error-message" role="alert">{employeeFormError}</p>
                )}
                <div className="form-actions">
                  <button
                    className="login-button"
                    type="submit"
                    disabled={isSavingEmployee}
                  >
                    {isSavingEmployee
                      ? 'Saving…'
                      : editingEmployee
                        ? 'Save changes'
                        : 'Save employee'}
                  </button>
                  <button
                    className="cancel-button"
                    type="button"
                    onClick={() => {
                      setEditingEmployee(null)
                      setEmployeeForm(emptyEmployeeForm)
                      setEmployeePhotoFile(null)
                      setIsEmployeeFormOpen(false)
                    }}
                    disabled={isSavingEmployee}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}

            {successMessage && (
              <p className="success-message" role="status">{successMessage}</p>
            )}

            <form className="search-form" onSubmit={handleSearch}>
              <label className="visually-hidden" htmlFor="employee-search">
                Search employees
              </label>
              <input
                id="employee-search"
                type="search"
                maxLength={100}
                placeholder="Search name, department, or location"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
              <button type="submit" disabled={isLoading}>
                {isLoading ? 'Searching…' : 'Search'}
              </button>
              {activeSearch && (
                <button
                  className="clear-search-button"
                  type="button"
                  onClick={clearSearch}
                  disabled={isLoading}
                >
                  Clear
                </button>
              )}
            </form>

            {employees.length === 0 ? (
              <p className="empty-state">
                {activeSearch
                  ? 'No employees matched your search.'
                  : 'There are no employee records yet.'}
              </p>
            ) : (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Employee</th>
                      <th scope="col">Department</th>
                      <th scope="col">Location</th>
                      <th scope="col">Work arrangement</th>
                      {userRole === 'admin' && <th scope="col">Company email</th>}
                      {userRole === 'admin' && <th scope="col">Salary</th>}
                      {userRole === 'admin' && <th scope="col">Actions</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {employees.map((employee) => (
                      <tr key={employee.employee_id}>
                        <td>
                          <div className="employee-cell">
                            <span className="avatar" aria-hidden="true">
                              {employeePhotoUrls[employee.employee_id] ? (
                                <img
                                  src={employeePhotoUrls[employee.employee_id]}
                                  alt=""
                                />
                              ) : (
                                <svg viewBox="0 0 40 40" focusable="false">
                                  <circle cx="20" cy="14" r="7" />
                                  <path d="M7 35c.8-7.6 5.8-12 13-12s12.2 4.4 13 12" />
                                </svg>
                              )}
                            </span>
                            {userRole === 'admin' && (
                              <label className="photo-upload-button" title="Upload profile photo">
                                <span aria-hidden="true">{photoUploadEmployeeId === employee.employee_id ? '…' : '＋'}</span>
                                <input
                                  type="file"
                                  accept="image/png,image/jpeg,.png,.jpg,.jpeg"
                                  aria-label={`Upload profile photo for ${employee.name}`}
                                  disabled={photoUploadEmployeeId === employee.employee_id}
                                  onChange={(event) => {
                                    handleExistingEmployeePhoto(employee, event.target.files?.[0])
                                    event.target.value = ''
                                  }}
                                />
                              </label>
                            )}
                            <span>
                              <strong>{employee.name}</strong>
                              <small>Employee #{employee.employee_id}</small>
                            </span>
                          </div>
                        </td>
                        <td>{employee.department}</td>
                        <td>{employee.location}</td>
                        <td>
                          <span className="work-badge">
                            <span className="status-dot" aria-hidden="true" />
                            {employee.work_type === 'remote' ? 'Remote' : 'Office'}
                          </span>
                        </td>
                        {userRole === 'admin' && <td>{employee.emp_email}</td>}
                        {userRole === 'admin' && (
                          <td>
                            {employee.salary == null
                              ? '—'
                              : new Intl.NumberFormat('en-IN', {
                                  style: 'currency',
                                  currency: 'INR',
                                  maximumFractionDigits: 0,
                                }).format(employee.salary)}
                          </td>
                        )}
                        {userRole === 'admin' && (
                          <td>
                            <div className="employee-row-actions">
                              <button
                                className="row-action edit-action"
                                type="button"
                                onClick={() => startEditingEmployee(employee)}
                                disabled={deletingEmployeeId === employee.employee_id}
                              >
                                Edit
                              </button>
                              <button
                                className="row-action delete-action"
                                type="button"
                                onClick={() => handleDeleteEmployee(employee)}
                                disabled={deletingEmployeeId === employee.employee_id}
                              >
                                {deletingEmployeeId === employee.employee_id
                                  ? 'Deleting…'
                                  : 'Delete'}
                              </button>
                            </div>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {errorMessage && (
              <p className="error-message page-error" role="alert">{errorMessage}</p>
            )}

            <div className="pagination" aria-label="Employee pages">
              <button 
                type="button"
                onClick={() => loadPage(directory.page - 1)}
                disabled={isLoading || directory.page <= 1}
              >
                Previous
              </button>
              <span>Page {directory.page} of {totalPages}</span>
              <button
                type="button"
                onClick={() => loadPage(directory.page + 1)}
                disabled={isLoading || directory.page >= directory.total_pages}
              >
                Next
              </button>
            </div>
          </section>
        </>
      )}
    </main>
  )
}

export default App
