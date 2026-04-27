import request from '../request.js'

export const getUsers = () => request.get('/admin/users')
