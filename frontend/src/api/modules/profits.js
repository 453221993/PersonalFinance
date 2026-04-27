import request from '../request.js'

export const getCalendar = (year, month) => request.get('/profits/calendar', { params: { year, month } })
export const getSummary = (type) => request.get('/profits/summary', { params: { type } })
export const getDashboard = () => request.get('/profits/dashboard')
export const getIntraday = () => request.get('/profits/intraday')
