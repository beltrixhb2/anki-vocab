# Pares de idiomas en Duolingo y Loecsen

## ¿Qué estudian quienes eligen el inglés como lengua de partida?

### Takeaway

Español y francés encabezan ambas plataformas. Les siguen japonés en el catálogo de Duolingo y alemán entre los estudiantes activos de Loecsen. La diferencia que más afecta al catálogo de Anki es el hindi, quinto desde inglés en Duolingo. [Catálogo de Duolingo en JSON](https://www.duolingo.com/api/1/courses/list) · [Informe de Loecsen](https://www.loecsen.com/en/language-report?e=2026)

### Cited Findings

Cada fila tiene el inglés como lengua de partida. La columna de Duolingo contiene el valor público de `num_learners` consultado el 9 de diciembre de 2026. La de Loecsen cuenta estudiantes que practicaron al menos cinco minutos en el idioma entre el 1 de enero y el 30 de noviembre de 2026. El informe de Loecsen muestra ocho destinos por lengua de partida. [Duolingo](https://www.duolingo.com/api/1/courses/list) · [Loecsen, «What English speakers learn» y «Method»](https://www.loecsen.com/en/language-report?e=2026)

| Destino desde inglés | Puesto Duolingo | Contador Duolingo | Puesto Loecsen | Activos Loecsen |
|---|---:|---:|---:|---:|
| Español | 1 | 41.845.260 | 1 | 6.279 |
| Francés | 2 | 22.546.168 | 2 | 5.915 |
| Japonés | 3 | 17.685.669 | 7 | 2.829 |
| Alemán | 4 | 15.856.354 | 3 | 4.481 |
| Hindi | 5 | 13.441.266 | Fuera de los ocho | — |
| Coreano | 6 | 11.866.091 | 5 | 3.091 |
| Italiano | 7 | 10.075.887 | 6 | 2.981 |
| Chino (simplificado en Duolingo) | 8 | 9.331.867 | 4 | 3.288 |
| Ruso | 9 | 8.069.305 | Fuera de los ocho | — |
| Árabe | 10 | 6.518.213 | Fuera de los ocho | — |
| Portugués | 11 | 4.661.108 | Fuera de los ocho | — |
| Tailandés | Sin curso desde inglés en el catálogo consultado | — | 8 | 1.287 |

El catálogo de Duolingo devuelve 313 filas. Hay 289 pares con un contador positivo y origen distinto del destino, de los que 39 parten del inglés. El curso monolingüe inglés→inglés queda fuera del cálculo. Es un curso de inglés para estudiantes intermedios o avanzados que usa el propio idioma como vehículo. [Catálogo de Duolingo](https://www.duolingo.com/api/1/courses/list) · [Descripción de Duolingo](https://blog.duolingo.com/2025-duolingo-language-report/)

Para repetir la consulta se necesitan `curl` y `jq`. El valor `en` selecciona los cursos desde inglés, `es` selecciona los cursos desde español y una cadena vacía devuelve todos los pares ordenados. El catálogo se actualiza, por lo que las cifras pueden variar con el día de consulta. [Datos originales](https://www.duolingo.com/api/1/courses/list)

```sh
curl -fsSL 'https://www.duolingo.com/api/1/courses/list' |
  jq -r --arg origen en '
    map(select(.num_learners > 0 and .from_language_id != .learning_language_id))
    | map(select($origen == "" or .from_language_id == $origen))
    | sort_by(-.num_learners)[]
    | [.from_language_id, .learning_language_id, .num_learners]
    | @tsv'
```

### Inferences

- Los siete destinos presentes entre los ocho primeros de ambas plataformas son español, francés, japonés, alemán, coreano, italiano y chino. Añadir hindi cubre los ocho primeros de Duolingo y amplía el juego de escrituras que conviene probar en Anki con devanagari. [Duolingo](https://www.duolingo.com/api/1/courses/list) · [Loecsen](https://www.loecsen.com/en/language-report?e=2026)

### Gaps

- Duolingo publica el contador y los códigos del curso. No especifica en el archivo una ventana de actividad, una política de deduplicación entre cursos ni la lengua materna de cada estudiante. Por eso se comparan los números dentro de cada plataforma. [Datos originales](https://www.duolingo.com/api/1/courses/list)
- La cabecera de Loecsen registra 185.882 estudiantes y 54 idiomas en el periodo. La metodología permite que una persona aparezca en varios destinos. El informe publica cifras por par, sin dar el número de personas únicas que usaron el inglés como origen. [Informe y metodología](https://www.loecsen.com/en/language-report?e=2026)

## ¿Qué pares encabezan el catálogo al incluir todas las lenguas de partida?

### Takeaway

Español→inglés encabeza ambas fuentes. En Duolingo le siguen inglés→español y chino simplificado→inglés. En Loecsen, portugués→inglés y ruso→inglés. [Duolingo](https://www.duolingo.com/api/1/courses/list) · [Loecsen, «The most common language pairs»](https://www.loecsen.com/en/language-report?e=2026)

### Cited Findings

Las siguientes posiciones se calcularon sobre los 289 pares bilingües con un contador positivo de Duolingo y se contrastaron con el orden que publica Loecsen para el periodo enero–noviembre de 2026. [Datos de Duolingo](https://www.duolingo.com/api/1/courses/list) · [Datos de Loecsen](https://www.loecsen.com/en/language-report?e=2026)

| Puesto | Duolingo | Contador | Loecsen | Activos |
|---:|---|---:|---|---:|
| 1 | Español → inglés | 53.812.943 | Español → inglés | 14.237 |
| 2 | Inglés → español | 41.845.260 | Portugués → inglés | 9.480 |
| 3 | Chino simplificado → inglés | 34.038.375 | Ruso → inglés | 7.233 |
| 4 | Portugués → inglés | 23.496.748 | Francés → inglés | 7.058 |
| 5 | Inglés → francés | 22.546.168 | Inglés → español | 6.279 |
| 6 | Ruso → inglés | 19.424.474 | Inglés → francés | 5.915 |
| 7 | Hindi → inglés | 18.886.032 | Árabe → inglés | 4.577 |
| 8 | Árabe → inglés | 18.664.800 | Indonesio → inglés | 4.562 |
| 9 | Inglés → japonés | 17.685.669 | Inglés → alemán | 4.481 |
| 10 | Francés → inglés | 16.829.670 | Turco → inglés | 3.445 |

- En el catálogo consultado, español→chino simplificado suma 1.657.384 y es el noveno de los trece pares con contador positivo desde español. Inglés→italiano ocupa el séptimo puesto desde inglés en Duolingo y el sexto en Loecsen. [Duolingo](https://www.duolingo.com/api/1/courses/list) · [Loecsen](https://www.loecsen.com/en/language-report?e=2026)
- Con otra extracción del catálogo, el Instituto Cervantes asignó 48,8 millones de los 72,05 millones de estudiantes de español a cursos con inglés como origen, el 67,7 %. La cifra corresponde a la extracción del informe y difiere del valor obtenido el 9 de diciembre. [Instituto Cervantes, informe de 2026, cuadros 4 y 5](https://observatoriodelespanol.cervantes.org/documentos/Informe_El_Espanol_lengua_para_el_mundo_2026.pdf#page=70)

### Inferences

- Si se amplía el catálogo desde español después de incorporar el mandarín solicitado, español→inglés es la primera incorporación que señalan las dos plataformas. Su posición demuestra la importancia de conservar la dirección del par en el selector y en los datos de uso. [Duolingo](https://www.duolingo.com/api/1/courses/list) · [Loecsen](https://www.loecsen.com/en/language-report?e=2026)

### Gaps

- Las poblaciones, la oferta de cursos y la actividad mínima difieren entre plataformas. Los datos cubren el uso de esos productos y dejan abierta la distribución conjunta de estudiantes en centros educativos, otras aplicaciones y Anki. [Duolingo](https://www.duolingo.com/api/1/courses/list) · [Método de Loecsen](https://www.loecsen.com/en/language-report?e=2026)

## ¿Qué cambia al mirar idiomas de destino o países?

### Takeaway

El hindi ocupa el décimo puesto global por destino en el informe de Duolingo de 2025 y el quinto en los cursos bilingües desde inglés en el catálogo de diciembre de 2026. Las dos mediciones responden a preguntas diferentes y cubren periodos distintos. [Informe anual](https://blog.duolingo.com/2025-duolingo-language-report/) · [Catálogo direccional](https://www.duolingo.com/api/1/courses/list)

### Cited Findings

- El informe anual de Duolingo agrega por país o por idioma a quienes estudiaron entre el 1 de octubre de 2024 y el 30 de septiembre de 2025. Por destino, el orden publicado es inglés, español, francés, japonés, alemán, coreano, italiano, chino, portugués e hindi. Que el inglés encabezara 154 países significa que fue el destino más estudiado en esos países. [Informe y método de Duolingo](https://blog.duolingo.com/2025-duolingo-language-report/)

### Inferences

- Un país multilingüe puede aportar estudiantes desde distintas lenguas de partida. Para decidir qué pares ofrecer al seleccionar inglés en Anki, el contador por curso y la actividad por lengua de partida permiten hacer esa distinción. [Catálogo de Duolingo](https://www.duolingo.com/api/1/courses/list) · [Metodología de Loecsen](https://www.loecsen.com/en/language-report?e=2026)

### Gaps

- Ninguna de las dos fuentes distingue, para inglés→español, preferencias por español de España, de México o de otros países. Tampoco cuantifican qué variantes de inglés prefieren como lengua de partida. Esa selección corresponde al diseño del catálogo. [Duolingo](https://www.duolingo.com/api/1/courses/list) · [Loecsen](https://www.loecsen.com/en/language-report?e=2026)
