import { useState } from 'react'
import { FormError } from './Feedback'
import useAction from '../hooks/useAction'
import { useSession } from '../hooks/useSession'

export function DrawButton({ event, onUpdate }) {
  const action = useAction()
  async function draw() {
    if (!window.confirm('Случайно распределить допущенные команды по парам? Повторить жеребьёвку или перейти к ручным матчам после этого нельзя.')) return
    const rounds = await action.send('events/' + event.id + '/bracket/', {})
    if (rounds) onUpdate(rounds)
  }
  return <div className="draw-panel">
    <div><h3>Турнирная сетка</h3><p>Одна игра до победы. Проигравшая команда выбывает.</p></div>
    <button className="button" disabled={action.busy} onClick={draw}>Провести жеребьёвку</button>
    <FormError error={action.error} />
  </div>
}

function Game({ game, event, onUpdate }) {
  const [editing, setEditing] = useState(false)
  const { notify } = useSession()
  const action = useAction()

  async function score(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.currentTarget))
    if (Number(body.home_score) === Number(body.away_score)) {
      return action.invalid({ score: 'Нужен победитель. Укажите итоговый счёт без ничьей.' })
    }
    const rounds = await action.send('events/' + event.id + '/bracket/' + game.id + '/', body, 'PUT')
    if (rounds) {
      setEditing(false)
      onUpdate(rounds)
      notify('Счёт сохранён')
    }
  }

  return <div className="game">
    {['home', 'away'].map(side => (
      <div key={side} className={game.winner && game[side] === game.winner ? 'side won' : 'side'}>
        {game[side] || <small>{game.bye ? 'Без соперника' : 'Ожидает победителя'}</small>}
        <b>{game[side + '_score'] ?? '–'}</b>
      </div>
    ))}
    {onUpdate && game.home && game.away && !editing &&
      <button className="text-link" onClick={() => setEditing(true)}>
        {game.winner ? 'Изменить счёт' : 'Внести счёт'}
      </button>}
    {editing && <form onSubmit={score}>
      {['home', 'away'].map(side => <label key={side}>{game[side]}
        <input required type="number" min="0" max="2147483647" name={side + '_score'} defaultValue={game[side + '_score'] ?? ''} />
      </label>)}
      <button className="button" disabled={action.busy}>Сохранить</button>
      <button type="button" className="text-link" disabled={action.busy}
        onClick={() => { action.clear(); setEditing(false) }}>Отмена</button>
      <FormError error={action.error} />
    </form>}
  </div>
}

export default function Bracket({ rounds, event, onUpdate }) {
  const champion = rounds.at(-1)[0].winner
  return <div className="bracket">
    <div className="section-head">
      <h3>Турнирная сетка</h3>
      {champion && <strong className="champion">Победитель · {champion}</strong>}
    </div>
    <div className="rounds" role="region" aria-label="Раунды турнира" tabIndex={0}>
      {rounds.map((games, index) => <div key={index} className="round">
        <p className="eyebrow">{games.length === 1 ? 'Финал' : games.length === 2 ? 'Полуфиналы' : '1/' + games.length + ' финала'}</p>
        <div className="games">
          {games.map(game => <div className="slot" key={game.id}>
            <Game game={game} event={event} onUpdate={onUpdate} key={JSON.stringify([game.home, game.away])} />
          </div>)}
        </div>
      </div>)}
    </div>
  </div>
}
