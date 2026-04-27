import request from '../request.js'

export const getHoldings = () => request.get('/holdings')
export const createHolding = (data) => request.post('/holdings', data)
export const updateHolding = (id, data) => request.put(`/holdings/${id}`, data)
export const deleteHolding = (id) => request.delete(`/holdings/${id}`)
export const searchFunds = (q) => request.get('/funds/search', { params: { q } })
