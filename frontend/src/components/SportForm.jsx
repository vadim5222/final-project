import { useForm } from "react-hook-form"
import { useSession } from "../hooks/useSession"
import axiosRequest from "../api/axiosRequest"



const SportForm = ({saved}) => {

    const {register, handleSubmit} = useForm()
    const {notify} = useSession()

    const addSport = async (data) => {
        try{
            const response = await axiosRequest.post('/sports/', {
                'name': data.name
            })
            if (response){
                console.log(response)
                saved()
            }
        }catch(e){
            console.error(e)
        }finally{
            console.log('запрос завершен')
        }
    }

    return(
        <>
        <form className="form-grid panel" onSubmit={handleSubmit(addSport)}>
            <input type="text" {...register('name')} />
            <button className="button" type="submit">Добавить</button>
        </form>
        </>
    )
}

export default SportForm