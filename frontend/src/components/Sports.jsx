import useData from "../hooks/useData"
import DataTable from "./DataTable"
import { useState } from "react"
import { DeleteButton } from "./Forms"
import SportForm from "./SportForm"






const Sports = () => {

    const sports = useData('sports', true)
    const [viewForm, setViewForm] = useState(false)

    function saved(){
        setEditing(null)
        sports.reload()
    }

    return (
        <section className="venues">
            <div className="section-head flex">
                <h2>Виды спорта</h2>
                <button className="button" onClick={() => setViewForm(!viewForm)}>Добавить вид спорта</button>
            </div>
            <div>
                {viewForm && <SportForm saved={saved}/>}
            </div>
            {sports.data && <DataTable items={sports.data} headers={['Название', 'Действия']}
                cells={sport => [sport.name, (
                    <div>
                        <DeleteButton name={sport.name} path={'sports/' + sport.id + '/'} onDelete={sports.reload}></DeleteButton>
                    </div>
                )]}
            />}
        </section>
    )
}

export default Sports