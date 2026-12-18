import axios from 'axios'
import { apiBase } from './client.js'

const axiosRequest = axios.create({
    baseURL: apiBase
})

axiosRequest.interceptors.request.use(config => {
    const token = sessionStorage.getItem('start.access')
    if (token){
        config.headers.Authorization = `Bearer ${token}`
    }
    return config
})

export default axiosRequest
