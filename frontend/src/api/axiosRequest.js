import axios from 'axios'


const baseUrl = 'http://127.0.0.1:8000/api'

const axiosRequest = axios.create({
    baseURL: baseUrl
})

axiosRequest.interceptors.request.use(config => {
    const token = sessionStorage.getItem('start.access')
    if (token){
        config.headers.Authorization = `Bearer ${token}`
    }
    return config
})

export default axiosRequest