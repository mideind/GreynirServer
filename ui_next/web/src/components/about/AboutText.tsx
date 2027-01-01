import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { ROUTES, answerPath } from '@/routes'
import styles from './AboutText.module.css'

const GITHUB = 'https://github.com/mideind/'
const EXAMPLE_QUESTION = 'Hver er forsætisráðherra?'

function External({ to, children }: { to: string; children: ReactNode }) {
  return (
    <a href={to} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  )
}

/** What Greynir is, how it works and what it is built on */
export function AboutText() {
  return (
    <div className={styles.text}>
      <section>
        <p className={styles.lead}>
          Greynir er málgreinir fyrir íslensku. Hann les fréttir jafnóðum, greinir hverja málsgrein
          og man hverjir og hvað koma þar fyrir.
        </p>
        <p>
          Greynir er þróaður af <External to="https://mideind.is">Miðeind ehf.</External>{' '}
          Upphafsmaður hans er{' '}
          <External to="https://mideind.is/is/sagan">Vilhjálmur Þorsteinsson</External>.
        </p>
      </section>

      <section>
        <h2>Hvernig vinnur Greynir?</h2>
        <p>
          Greynir sækir nýjustu fréttir og greinar af helstu íslensku fréttavefjunum og þáttar
          textann í málsgreinatré samkvæmt innbyggðum málfræðireglum fyrir íslensku. Trén
          endurspegla setningarhluta, svo sem frumlög, andlög og aðra nafnliði, sagnliði og
          forsetningarliði.
        </p>
        <p>
          Litið er til falls, tölu, kyns, persónu og annarra málfræðieiginleika til að finna sem
          réttasta greiningu hverrar málsgreinar. Slík greining getur þó aldrei orðið fullkomin,
          enda er tungumálið afar sveigjanlegt verkfæri.
        </p>
        <p>
          Upp úr trjánum eimar Greynir upplýsingar á borð við nöfn fólks, titla og starfsheiti, og
          skilgreiningar á sérnöfnum. Hann flokkar fréttirnar líka eftir efni og finnur þær sem
          segja frá því sama.
        </p>
      </section>

      <section>
        <h2>Hvað get ég gert hér?</h2>
        <ul>
          <li>
            <Link to={ROUTES.feed}>Lesið fréttir</Link> og smellt á hvaða orð sem er til að sjá
            beygingu þess og hlutverk í setningunni.
          </li>
          <li>
            Skoðað <Link to={ROUTES.overview}>fólk, staði og orð</Link> sem eru áberandi í fréttum.
          </li>
          <li>
            Slegið inn eigin texta og fengið <Link to={ROUTES.analysis}>trjágreiningu</Link> á
            honum.
          </li>
          <li>
            Spurt spurninga á venjulegri íslensku í leitarreitnum, til dæmis „
            <Link to={answerPath(EXAMPLE_QUESTION)}>{EXAMPLE_QUESTION}</Link>“
          </li>
        </ul>
      </section>

      <section>
        <h2>Er þetta alltaf rétt?</h2>
        <p>
          Nei. Greynir vinnur vélrænt og getur misskilið það sem hann les. Samantektir á fréttum eru
          líka vélgerðar, og myndir af fólki eru fundnar með sjálfvirkri leit á vefnum. Við hvert
          svar stendur hvaðan það er fengið, og frá hverri frétt er hægt að fara á vef miðilsins sem
          birti hana.
        </p>
      </section>

      <section>
        <h2>Nafnið</h2>
        <p>
          Nafnið <b>Greynir</b> er samsett úr orðunum <i>grey</i>, <i>greinir</i> og <i>reynir</i>{' '}
          (no. og so.), sbr. <i>Greyið hann Greynir reynir að greina þessa grein</i>.
        </p>
        <blockquote>
          Sem nafnorð vísar <i>reynir</i> til Reynimels 40 í Reykjavík þar sem amma mín og afi
          (alnafni) bjuggu, og ég sjálfur í barnæsku – og til Reynis Hugasonar heitins sem var
          fyrsti vinnuveitandi minn á sviði hugbúnaðargerðar. <cite>– V.Þ.</cite>
        </blockquote>
      </section>

      <section>
        <h2>Opinn hugbúnaður</h2>
        <p>
          Frumforrit Greynis eru opin og aðgengileg á GitHub. Þessi vefur og gagnavinnslan að baki
          honum eru í <External to={GITHUB + 'GreynirServer'}>GreynirServer</External>, með leyfinu{' '}
          <External to="https://www.gnu.org/licenses/gpl-3.0.html">GNU GPL v3</External>.
        </p>
        <p>
          Þáttarinn sjálfur, <External to={GITHUB + 'GreynirEngine'}>GreynirEngine</External>, er
          sjálfstæður <External to="https://pypi.org/project/reynir/">Python-pakki</External> með
          MIT-leyfi. Honum fylgir{' '}
          <External to={GITHUB + 'GreynirEngine/blob/master/src/reynir/Greynir.grammar'}>
            samhengisfrjáls málfræði
          </External>{' '}
          fyrir íslensku. Aðferðinni er lýst í{' '}
          <External to="https://aclanthology.org/R19-1160/">fræðigrein frá 2019</External> eftir
          Vilhjálm Þorsteinsson, Huldu Óladóttur og Hrafn Loftsson.
        </p>
      </section>

      <section>
        <h2>Gögn og styrkir</h2>
        <p>
          Greynir byggir á opnum gögnum{' '}
          <External to="https://bin.arnastofnun.is">Beygingarlýsingar íslensks nútímamáls</External>{' '}
          (BÍN), sem notuð er samkvæmt{' '}
          <External to="https://bin.arnastofnun.is/gogn/mimisbrunnur/">CC BY-SA 4.0 leyfi</External>
          :{' '}
          <i>
            Beygingarlýsing íslensks nútímamáls. Stofnun Árna Magnússonar í íslenskum fræðum.
            Höfundur og ritstjóri Kristín Bjarnadóttir.
          </i>
        </p>
        <p>
          Útlínur Íslands á kortinu eru úr{' '}
          <External to="https://www.naturalearthdata.com">Natural Earth</External> og hnit bæja úr{' '}
          <External to="https://github.com/sveinbjornt/iceaddr">iceaddr</External>.
        </p>
        <p>Greynisverkefnið hlaut styrki úr Máltæknisjóði í desember 2016 og desember 2017.</p>
      </section>
    </div>
  )
}
