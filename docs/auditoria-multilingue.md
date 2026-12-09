# Auditoría de anki-vocab

9 de diciembre de 2026 · Versión 0.2.0 · Revisión `158a618` · macOS arm64

## Resultado en la rama de mejora

La rama `mejora/calidad-multilingue` distribuye once pares y usa **inglés → español** al configurar una instalación nueva. Desde inglés también incluye francés, japonés, alemán, hindi, coreano, italiano y mandarín. Desde español incluye francés, alemán y mandarín. La selección y las cifras por dirección están en el [informe sobre los pares más estudiados](../reports/Pares%20de%20idiomas%20más%20estudiados.md).

| Prioridad del hallazgo original | Qué probé en la rama | Resultado observado |
|---|---|---|
| Integridad de los medios | Aceptar una frase de `louer`, cancelar otra, aceptarla después y comparar los bytes del archivo local y del medio de Anki. | Cancelar conservó los archivos. Las dos frases aceptadas quedaron asociadas a audios distintos. En una vista previa de texto hubo cero llamadas al proveedor de voz. |
| Identidad y reintentos | Repetir las cinco respuestas originales, incluidas `dormir → dormir` y ambas acepciones de `probar`. Lanzar desde dos hilos el mismo pedido con el complemento procesando las llamadas en serie. | Cinco notas en la primera pasada, cero altas en la segunda. Las peticiones concurrentes guardaron una sola copia en un tipo nuevo y en uno antiguo con la palabra como primer campo. |
| Plantillas y mazos existentes | Crear los once tipos distribuidos y los nueve tipos de autoría del ensayo original. Actualizar las plantillas en una copia que ya tenía una tarjeta con siete repasos. | Producción y reconocimiento generaron tarjetas sin audio. Escucha apareció al proporcionar un clip. La actualización conservó los identificadores de nota y tarjeta y el contador de siete repasos. |
| Escrituras y lecturas | Renderizar las 21 combinaciones de texto del ensayo, incluyendo hebreo como origen, árabe y persa como destino y el marcador literal `<sujet>`. | El HTML de Anki conservó los textos, marcó el idioma en ambas caras y usó dirección automática. Los presets de mandarín mostraron `银行 · yínháng` y `行走 · xíngzǒu` en la respuesta. |
| Fallos de lote y calidad de texto | Mezclar una entrada válida con un fallo, repetir con traducción fijada incompatible, editar una explicación en la vista previa y ejecutar una importación con BOM y barras literales. | El lote mixto devolvió `2`. La traducción incompatible se rechazó antes de crear la nota. La edición conservó el resto de la entrada. Un archivo mal formado indica el número de línea. |

**Muestra en servicios reales.** Generé una entrada con OpenAI por cada preset distribuido y guardé las respuestas finales para que las pruebas se puedan repetir sin credenciales. En una primera pasada, el nombre `es-zh` correspondió a un preset personal. Repetí esa generación seleccionando el preset distribuido mediante `builtin:es-zh`. El ensayo también encontró una explicación francesa escrita en francés para un estudiante hispanohablante y una lectura coreana que contenía conjugaciones. La aplicación ahora puede pedir una corrección de esos campos. Para coreano emplea una lectura en hangul y comprueba la terminación de los verbos con ㄷ ante 다. La muestra final de `듣다` produjo `듣따`, como recoge el diccionario del Instituto Nacional de la Lengua Coreana. [Respuestas de los once pares](../tests/fixtures/catalog.json) · [Diccionario básico de coreano, entrada 듣다](https://krdict.korean.go.kr/eng/dicSearch/SearchView?ParaWordNo=74104) · [Reglas oficiales de pronunciación, artículo 23](https://www.korean.go.kr/front/page/pageView.do?mn_id=72&page_id=P000102)

Probé también audio externo. La síntesis devolvió MP3 decodificables para `行走` (1,66 s) y `lo studente` (1,92 s). En el ensayo italiano, Commons respondió con HTTP 403 al descargar la grabación y la aplicación recurrió a la voz configurada. La búsqueda de `livre` sí descargó un WAV de 1,22 s y conservó la atribución a Aemines3, la ficha del archivo y la licencia CC BY 4.0. Las duraciones proceden de `ffprobe`. [Grabación de *livre*](https://commons.wikimedia.org/wiki/File:LL-Q150_(fra)-Aemines3-livre.wav)

**Prioridad pendiente.** La revisión lingüística de una muestra más amplia sigue siendo el siguiente paso. Por ejemplo, la entrada francesa final acierta al elegir `essayer` para la ropa, pero su explicación atribuye al pronombre de *je l’essaie* la función de identificar a quien lleva la prenda. Ahí *l’* representa el objeto que se prueba. Corregí esa frase en la vista previa y comprobé el texto guardado en Anki. El preset de francés también incorpora esa distinción. Una entrada por pareja mide que la integración funciona. La escucha por hablantes de cada variedad y las pruebas visuales en AnkiDroid y AnkiMobile siguen pendientes. [Muestra francesa](../tests/fixtures/catalog.json)

La revisión de la PR añadió tres reproducciones. Una plantilla antigua con el encabezado francés `Définition` permitió cambiarlo a `Sens` y ver el cambio en la vista previa. En Anki, después de guardar `bank → la orilla`, pedir `bank` sin contexto abrió la vista previa. Aceptar la misma acepción conservó una nota y aceptar `el banco` añadió la segunda. El resultado fue el mismo con un tipo de nota antiguo y uno nuevo. Por último, `--new-preset it-pl` creó y validó el par cuando la configuración ya lo seleccionaba, tanto a nivel general como en el perfil.

La suite cubrió 185 pruebas distintas en macOS. Con Python 3.10 pasaron 166 y se omitieron las 19 de integración con Anki. Con Python 3.13 y el complemento instalado pasaron 171 y se omitieron las 14 verificaciones específicas de Python 3.10. Del paquete instalable cargué los once presets y resolví sus 33 plantillas.

Para reproducir los resultados de esta rama, la suite usa respuestas guardadas y colecciones desechables. El segundo comando añade las bibliotecas de Anki Desktop y la implementación instalada de AnkiConnect en macOS.

```sh
uv run --locked --python 3.10 python -m pytest -q
ANKI_AUDIT_PACKAGES=/Applications/Anki.app/Contents/Resources/app_packages \
ANKI_AUDIT_ADDON="$HOME/Library/Application Support/Anki2/addons21/2055492159" \
uv run --locked --python 3.13 python -m pytest -q
```

## Diagnóstico de la versión 0.2.0 en 158a618

**Empezaría por proteger las notas que ya estudias.** Al rechazar una nota de prueba, el audio de una nota anterior cambió de frase. Después corregiría la identidad de las notas y la creación de plantillas. En una colección nueva, la aplicación guardó tres de cinco entradas reales de francés y alemán. Las cinco órdenes terminaron con código `0`.

## Cinco entradas reales, de principio a fin

Generé estas entradas con `gpt-5.6-luna`, los dos presets distribuidos, esquema estricto, contexto y traducción fijada. Guardé la respuesta de cada consulta y la pasé de nuevo por la CLI con `--no-audio`, en orden, con un mazo y un tipo de nota distintos para cada idioma. En la repetición sustituí únicamente la generación por la respuesta guardada y el transporte HTTP local por llamadas al complemento. Anki y AnkiConnect hicieron las búsquedas, validaciones y escrituras sobre una colección temporal.

| Entrada y contexto | Qué produjo el modelo | Resultado al añadirla |
|---|---|---|
| `dormir → dormir`, descansar por la noche | Ambos términos correctos. Ejemplo francés, traducción española y conjugación. | La aplicación vació `term_source`. Anki rechazó la nota por primer campo vacío. |
| `probar → essayer`, una prenda | Pista `una prenda` y un primer ejemplo sobre una chaqueta. El segundo salta a intentar comprender un problema. | Nota creada. La respuesta enseña dos acepciones a quien recibió una pista sobre ropa. |
| `probar → goûter`, un plato | Pista `un plato` y un ejemplo coherente con la comida. | La búsqueda encontró la primera nota de `probar` y omitió esta acepción. |
| `llamar por teléfono → anrufen` | El ejemplo separa el prefijo, `Ich rufe dich heute Abend an`. La nota de uso empieza por `Anrufen bedeutet …`. | Nota creada con la explicación de uso en alemán. |
| `esperar → warten`, en la parada | La construcción es `warten auf + Akkusativ` y el ejemplo emplea `auf den Bus`. La explicación empieza por `Für „esperar algo o a alguien“ …`. | Nota creada con la explicación de uso en alemán. |

Las cinco respuestas respetaron la traducción suministrada y pasaron la validación del esquema. Las dos explicaciones alemanas incumplieron la regla del preset que pide español. El ejemplo de la chaqueta y el de intentar comprender corresponden a acepciones distintas en el diccionario. Las cinco consultas de texto tardaron entre 7,1 y 11,1 segundos, con mediana de 8,7. Es una muestra dirigida a reproducir problemas. Medir la calidad de las traducciones espontáneas, la frecuencia de estos errores y la pronunciación requiere otra muestra. [Larousse, *essayer*](https://www.larousse.fr/dictionnaires/francais/essayer/31088) · [Duden, *anrufen*](https://www.duden.de/rechtschreibung/anrufen) · [Duden, *warten*](https://www.duden.de/rechtschreibung/warten)

## Fallos que corregiría primero

### 1. Crítico · Rechazar una nota puede cambiar el audio de otra

Guardé `alquilar → louer` con `Je loue un vélo.`. Preparé `arrendar → louer` con `Nous louons la maison.` y respondí `n` a `--validate`. Quedó una sola nota. Su texto seguía diciendo `Je loue un vélo.`, pero el contenido del archivo al que apuntaba ya correspondía a `Nous louons la maison.`. Usé bytes identificables en lugar de voz para comprobar exactamente qué contenido quedó en disco. La escritura y la sustitución las hizo AnkiConnect.

El nombre del ejemplo depende del lema y omite la frase. En la prueba fue `fr_ex_louer.wav`. Con el TTS por defecto la misma colisión ocurre en el nombre `.mp3`. La CLI sube los medios antes de pedir confirmación y `storeMediaFile` usa el comportamiento de sustitución predeterminado del complemento. Dos notas aceptadas con el mismo lema y formato también comparten ese destino. Confirmaría antes de producir o subir los medios, usaría nombres de longitud acotada con una huella del contenido y solicitaría `deleteExisting=False`, guardando el nombre que devuelva Anki. Para el archivo local, escribir primero en un temporal y publicar al completar la descarga. La prueba de aceptación debe comparar los bytes de la primera nota después de cancelar, repetir o interrumpir la segunda inserción. Dos ejemplos distintos deben poder coexistir. Prueba `test_ankiconnect_real`. [Nombre del ejemplo](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/presets/_base.yaml#L17) · [Orden de operaciones](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/cli.py#L242) · [Subida del medio](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/anki.py#L101)

### 2. Alta · Los cognados idénticos desaparecen del anverso

`omit_if_same_as` intenta ocultar variantes que repiten el lema. Recorre también el término de origen y cualquier otro campo ordinario. Por eso `dormir → dormir` pierde su primer campo después de que el modelo haya hecho bien el trabajo. AnkiConnect indica que está vacío y la CLI lo cuenta como una omisión. Limitaría la eliminación de repeticiones a las filas morfológicas para las que se definió y distinguiría una nota inválida de un duplicado. La prueba corregida debe crear una nota de producción donde los dos términos de `dormir → dormir` sean visibles. Una entrada con el primer campo genuinamente vacío da error antes de producir audio. Pruebas `test_cognado` y `test_ankiconnect_real`. [Construcción de campos](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/notes.py#L109) · [Tratamiento del rechazo](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/cli.py#L233)

### 3. Alta · La búsqueda confunde palabras, acepciones y destinos

Con `tomar` guardado, Anki devolvió coincidencia para `mar`. También la devolvió para una palabra que solo estaba en un submazo y para el carácter literal `*`. La consulta rodea la entrada de comodines, abarca submazos y omite el tipo de nota. Un resultado basta para descartar el término antes de consultar el contexto o la traducción. Omitir esa búsqueda tampoco basta para guardar los dos sentidos de `probar`, porque Anki comprueba el primer campo. `--force` omite las comprobaciones locales, pero `addNote` sigue enviando `allowDuplicate=False`. El complemento rechazó otra traducción forzada con el mismo origen. [Búsqueda en la CLI](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/cli.py#L153) · [Opciones de la nota](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/notes.py#L148) · [Sintaxis de búsqueda de Anki](https://docs.ankiweb.net/manual/searching)

Usaría la búsqueda para obtener candidatos y compararía valores literales, idioma, tipo de nota y destino antes de omitir una entrada. Ante una traducción o un contexto explícitos, contrastar la acepción. Conservar una identidad estable por acepción que admita notas antiguas y repeticiones del mismo lote. `--force` requiere una semántica definida también en el envío final. El criterio de aceptación es poder estudiar `tomar` y `mar`, así como los dos sentidos de `probar`. Repetir el lote añade cero copias. Un cambio de mayúscula, artículo o diacrítico requiere las reglas de la pareja. Pruebas `test_busqueda`, `test_cinco_entradas` y `test_ankiconnect_real`.

### 4. Alta · Un preset válido en YAML puede resultar imposible de instalar en Anki

Probé nueve configuraciones mínimas de la ruta de autoría. Siete pasaron la carga y fallaron al crear el tipo en el motor de Anki. Fueron las de mandarín, tailandés, vietnamita, japonés, coreano, turco y finés. Las configuraciones de árabe y polaco conservaron todos los bloques y compilaron. El anexo detalla las decisiones morfológicas de estos nueve presets preparados para el ensayo.

El generador retira `gender`, `forms` o `conjugation` cuando procede. Las plantillas heredadas siguen mencionándolos y Anki lanza `CardTypeError`, incluso dentro de un bloque condicional. Cambiar `term_source` a `Origen` en el mapa produce el mismo fallo al crear un tipo nuevo. Al reutilizar un tipo existente observé otro problema. `--init --preset es-de` sobre el tipo francés conservó el encabezado `Exemple`. La suite original comprueba que la configuración carga y su Anki simulado acepta `createModel` sin compilar el HTML. [Generación del preset](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/authoring.py#L316) · [Creación del tipo](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/cli.py#L76) · [Prueba original del mandarín](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/tests/test_config.py#L295)

Para crear un tipo, resolvería las referencias de las tres plantillas contra el mapa final. Los bloques opcionales ausentes deben desaparecer y los campos renombrados deben resolverse en ambos lados. Antes de reutilizar un tipo existente, comprobar su compatibilidad con el idioma y mostrar qué encabezados o campos difieren. La comprobación de salida debe instalar los nueve tipos y producir una tarjeta con cada uno. Renombrar un campo conserva el contenido y modificar un tipo existente presenta una migración revisable que preserva identificadores, tarjetas e historial de repaso. Pruebas `test_plantilla`, `test_campo_renombrado` y `test_ankiconnect_real`.

### 5. Alta · El esquema acepta tarjetas que enseñan otra cosa

El mensaje de sistema asigna al idioma de origen «exactamente tres» campos y envía el resto al de destino. Las descripciones también exigen que `term_source`, `literal`, `example_source` y `example_2_source` estén en el idioma de origen. Además, una especificación generada para mandarín o árabe hereda la instrucción francesa `marqueur de discours` en la descripción de `pos`. El segundo ejemplo admite expresamente cambiar de sentido, como ocurrió con `essayer`. [Instrucción de sistema](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/presets/_base.yaml#L28) · [Descripciones de los campos](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/presets/_base.yaml#L65)

Con una respuesta controlada del SDK, pedí `attendre` en el contexto del autobús. El generador aceptó `espérer`, una definición de un espacio, una traducción de ejemplo en francés y cero etiquetas. Las cinco respuestas reales del primer apartado respetaron `-t`. Esta prueba demuestra qué acepta el programa cuando el proveedor se equivoca. Definiría el idioma de cada campo en un solo sitio. La validación debe comprobar contenido después de quitar espacios y verificar la traducción fijada con reglas explícitas de artículo y flexión. Ambos ejemplos deben mantener el sentido pedido. Para explicaciones largas dudosas, ofrecer corrección o revisión del campo. Los nombres, los préstamos y las citas breves necesitan margen. Daría por resuelto este punto cuando un error objetivo se señale antes de guardar y la persona pueda corregir una sola explicación sin regenerar toda la nota. Pruebas `test_semantica`, `test_muestra_guardada` y `test_plantilla`. [Validación tras la generación](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/llm.py#L151)

### 6. Alta · Puede elegirse una pronunciación de otro idioma o de otra palabra

En una respuesta controlada de Commons, el buscador de francés aceptó el archivo inglés de `pain` porque solo coteja la palabra extraída del título, dando por bueno el idioma de la consulta. `casefold()` hace iguales `Masse` y `Maße`. Para el turco, el comparador equipara `I` e `i` y distingue `İzmir` de `izmir`. Un nombre de locutor con guion también desplaza parte de ese nombre a la palabra extraída. Como control positivo, el comparador reconoce `café` en NFC y NFD y conserva el tono que diferencia `ma` de `má`. [Selección de pronunciación](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/audio.py#L56) · [Normalización Unicode](https://www.unicode.org/reports/tr15/) · [Reglas Unicode de mayúsculas por idioma](https://www.unicode.org/Public/UCD/latest/ucd/SpecialCasing.txt)

Hice tres búsquedas públicas con los parámetros de la aplicación. Para `livre`, 22 de los primeros 50 títulos pasaron su comparador. Para `Haus`, pasaron 0 de 31. Para `Nouveau Livre`, pasó 1 de 5. Estos números describen la respuesta de búsqueda de ese día. La cobertura total del proyecto y la calidad acústica requieren otras medidas. Commons publica idioma, transcripción, locutor y licencia para grabaciones como la tercera. La aplicación conserva el nombre local. [Ficha de *Nouveau Livre* en Commons](https://commons.wikimedia.org/wiki/File%3ALL-Q150_%28fra%29-LoquaxFR-Nouveau_Livre.wav)

Comprobaría idioma y transcripción, dando preferencia a una coincidencia ortográfica exacta en NFC y aplicando equivalencias adicionales por lengua. Guardar qué se pronunció, quién lo grabó y la fuente o voz utilizada. Si se busca `le livre` y se recupera `livre`, mostrar que el clip cubre el lema sin artículo. Para TTS, las peticiones de `pain` en francés e inglés resultaron idénticas con los ajustes por defecto. Añadir idioma y variedad a las instrucciones de los modelos que las admiten, y usar una frase que desambigüe cuando corresponda. La prueba corregida debe descartar resultados de otro idioma, conservar las lecturas distintas y permitir rastrear el origen de cada grabación. Pruebas `test_audio_identidad` y `test_tts_sin_lengua`. [Petición de síntesis](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/audio.py#L183)

### 7. Alta para importaciones · El resultado del lote puede ocultar pérdidas

| Situación reproducida | Resultado actual | Cambio y criterio de aceptación |
|---|---|---|
| Un término válido y otro con fallo de generación | Una nota guardada, un error en el registro y salida `0`. | Contar creadas, duplicadas, inválidas, canceladas, previsualizadas y fallidas. Devolver fallo parcial y permitir reintentar las líneas afectadas. |
| `-f - --validate`, dos términos por una tubería | Consume toda la entrada antes de confirmar. Genera dos veces, recibe fin de archivo, guarda cero notas y sale con `0`. | Confirmar mediante un terminal separado o avisar de la incompatibilidad antes de generar la primera entrada. |
| `--dry-run` con `archive_dir` | Ejecuta los dos pasos de audio y deja dos ficheros en el archivo local. Anki recibe cero medios. | Una vista previa de texto debe poder hacerse con cero escrituras y cero síntesis. Hoy `--dry-run --no-audio` evita las llamadas de audio. |
| Fichero con BOM y comentario inicial, o una cuarta columna tras `\|` | El comentario se convierte en palabra y la cuarta columna desaparece. | Aceptar UTF-8 con BOM, definir cómo representar una barra literal e informar del número de línea si sobra una columna. |

En la CLI, varios desenlaces distintos devuelven el mismo booleano y `main` evalúa el error según si se añadió alguna nota. El resumen de un lote cuenta como procesadas solo las creadas y las fallidas. Pruebas `test_lote_y_bom`, `test_validar_desde_stdin` y `test_vista_previa_y_codigo_de_salida`. [Lectura de lotes](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/cli.py#L42) · [Resumen y código de salida](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/cli.py#L467)

## Otros fallos reproducidos

| Prioridad | Hallazgo | Mejora verificable |
|---|---|---|
| Alta para nuevos pares | `--new-preset --config …` escribe el archivo y después intenta validarlo con la configuración predeterminada. En un directorio limpio devuelve `1`, deja el borrador instalado y el siguiente intento encuentra el nombre ocupado. | Validar primero en un temporal con la configuración y el perfil efectivos. Publicar el archivo de forma exclusiva y atómica tras validar. `test_borrador_con_config_explicita`. |
| Media | En los presets generados, el código noruego `no` se carga como el booleano `False`. Una etiqueta tan normal como `Definición: sentido principal` produce YAML ilegible. | Serializar estructuras con una biblioteca YAML, verificar los tipos cargados y comprobar que el recorrido escritura → lectura conserva los datos. `test_nombres_idiomas_y_yaml`. |
| Media | La CLI de autoría rechaza `es-zh-Hant`, `es-pt-BR` y `sr-Latn-es` por su expresión regular. Un archivo manual puede especificar códigos más ricos. | Aceptar origen y destino por separado como etiquetas BCP 47 y conservar los alias cortos existentes. `test_nombres_idiomas_y_yaml`. |
| Media | El patrón gramatical `place du <sujet> dans la phrase` llega a Anki como HTML. Al interpretarlo, el marcador `<sujet>` deja de ser texto visible. Las tablas de flexión sí escapan sus valores. | Escapar el texto léxico al convertirlo a HTML. Mantener el marcado generado por la aplicación para las tablas y las referencias de sonido. `test_notacion_literal`. |
| Media | En la ejecución desde otro directorio, con un `.env` local y otro de usuario, ganó el de usuario en la prueba de un marcador inocuo. Un archivo de palabras inexistente produjo `FileNotFoundError` sin gestionar. | Cargar explícitamente el `.env` del directorio actual tras las variables del entorno y presentar el nombre del archivo problemático antes de contactar con los servicios. `test_configuracion_local`. |
| Media | Un `Retry-After` HTTP expresado como fecha produce `ValueError` en el lector de medios. Un objeto AnkiConnect con `error: null` y sin `result` permite que `add_note` devuelva `None`. | Aceptar ambas formas de `Retry-After`, acotar la espera y comprobar la envoltura y el identificador de una nota creada. `test_reintento_con_fecha` y `test_respuesta_sin_resultado`. |

La autoría construye YAML interpolando texto y solo acepta dos grupos de dos o tres letras para el nombre. Las etiquetas normalizadas de idioma pueden incluir escritura y región. HTTP admite tanto segundos como una fecha para `Retry-After`. [Autoría de presets](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/authoring.py#L269) · [Etiquetas de idioma, W3C](https://www.w3.org/International/articles/language-tags/) · [RFC 9110, apartado 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3)

## Qué significa admitir un idioma

La herramienta distribuye español → francés y español → alemán. Los **21 ejemplos de escritura** del anexo llegaron al anverso y al reverso que genera Anki con la plantilla común, incluidos un origen en hebreo, un origen en japonés, persa con separador de anchura cero, devanagari, hangul y cirílico con acento. Este ensayo comprueba la conservación del texto en el HTML que entrega Anki. La fluidez, la dirección visual, la tipografía en cada dispositivo y el audio necesitan pruebas propias. La plantilla compartida carece de atributos `dir` y `lang` y alinea varias secciones con coordenadas físicas `left` y `right`. [Plantillas compartidas](https://github.com/beltrixhb2/anki-vocab/blob/158a6183bb5a52e0e155e938e224db2502a652a7/src/anki_vocab/presets/_base.yaml#L276) · [Dirección del texto en HTML, W3C](https://www.w3.org/International/questions/qa-html-dir)

| Grupo | Evidencia actual | Qué debería poder estudiar una persona |
|---|---|---|
| Francés, alemán y pares con alfabetos compartidos | Dos presets reales, cognado perdido, ejemplos con cambio de acepción y colisión de `ß/ss` en audio. | `dormir` conserva sus dos caras. `der See` y `die See` mantienen sus artículos y significados. La transcripción y la grabación indican si incluyen el artículo. |
| Polaco, ruso y lenguas con flexión o acento léxico significativo | El tipo de prueba polaco compiló. El HTML conservó `замо́к`. | Reconocer caso, aspecto y acento cuando distinguen usos. Poder aprender dos lecturas del mismo texto con ejemplos que revelen cuál se pide. |
| Turco, azerí y finés | Se midieron los dos sentidos del error de comparación de `I`. Los tipos de prueba turco y finés fallaron al retirar género. | Conservar el texto original y una clave de búsqueda adaptada a la lengua. Diferenciar el lema de la forma que apareció en una frase y mostrar el sufijo relevante. |
| Árabe, hebreo, persa y urdu | El tipo árabe de prueba compiló. Se conservaron cadenas en ambas direcciones y el separador persa. | Aislar origen, destino, audio e IPA. Revisar una frase mixta con comillas, cifras, paréntesis y palabras latinas en un móvil. Usar `lang`, dirección por campo y alineación lógica. [Texto bidireccional dentro de una línea, W3C](https://www.w3.org/International/articles/inline-bidi-markup/) |
| Mandarín, japonés y coreano | El HTML conservó los caracteres. Los tres tipos de prueba fallaron al eliminar campos opcionales. | Separar grafía, lectura y significado. Asociar la lectura de `行` a la palabra y al contexto, ofrecer kana en japonés y distinguir lectura didáctica de IPA. Dar al estudiante control sobre cuándo se revela la lectura. [Base de datos Unihan](https://www.unicode.org/reports/tr38/) |
| Tailandés, vietnamita y escrituras índicas | Pasaron texto tailandés y devanagari. La comparación conservó la diferencia entre `ma` y `má`. | Conservar marcas, tonos y grupos de caracteres al crear pistas. Si se destaca una palabra en un ejemplo, probar los límites de palabra de cada lengua. Un espacio tiene funciones distintas en tailandés, lao y jemer. [Separación de palabras y líneas, W3C](https://www.w3.org/International/articles/typography/linebreak.en.html) |
| Sueco, rumano y lenguas con artículo pospuesto | La plantilla mostró `huset`. La búsqueda nativa solo contempla la eliminación de prefijos configurados. | Distinguir la forma aprendida `huset` del lema de búsqueda `hus`. Pedir ambos al preset y etiquetar qué forma reproduce el clip. |
| Suajili y otras lenguas con clases nominales | El HTML conservó `watu`. El campo disponible para la clase se llama `gender`. | Enseñar `mtu / watu` y su concordancia mediante campos y etiquetas propios de la lengua. La clase y el plural deben servir de pista cuando sean el objetivo del repaso. |
| Variantes regionales, escrituras alternativas y lenguas con pocos recursos | El generador de nombres rechaza regiones y escrituras. La calidad de voz y el vocabulario de estas variedades siguen pendientes de evaluación. | Elegir `pt-BR` o `pt-PT`, `sr-Latn` o `sr-Cyrl` de forma explícita. Admitir una pronunciación desconocida y revisión humana. Para una lengua de signos harían falta un estímulo visual y una plantilla de estudio adecuados. |

**Dos controles positivos importan para la siguiente versión.** Con el tipo distribuido, reconocimiento y escucha habilitados y el campo de audio vacío, Anki 26.09.5 creó producción y reconocimiento. Al darle una referencia de sonido creó las tres tarjetas, aunque la marca interna de escucha estaba activa en ambos casos. Conviene conservar esa prueba de generación real. También conviene mantener las etiquetas cerradas, la comprobación previa al audio y la validación del esquema, que ya funcionan en sus respectivos ámbitos. [Generación condicional de tarjetas en Anki](https://docs.ankiweb.net/templates/generation.html)

## Hoja de ruta con criterios de salida

| Orden | Cambio | Cómo decidir que está listo |
|---|---|---|
| 1 · Integridad | Confirmación previa, medios con identidad propia, conservación de campos esenciales y errores distinguibles. | Cancelar o interrumpir una inserción modifica cero referencias o archivos de notas anteriores. `dormir` se guarda. Una nota inválida y un lote parcial devuelven códigos que permiten distinguirlos de una ejecución completa. |
| 2 · Identidad y compatibilidad | Comparación por acepción y pareja. Resolver plantilla, campos y destino antes de generar. Diseñar la migración sobre una copia de un mazo con historial. | Las cinco entradas guardadas en el anexo crean cinco notas y repetirlas crea cero. Los nueve tipos de prueba compilan. Dos ejecuciones simultáneas de la misma entrada preservan la unicidad. Los identificadores y el historial de las tarjetas anteriores sobreviven a la migración. |
| 3 · Calidad de aprendizaje | Una acepción por nota. Ejemplos y audio del mismo sentido. Campos de lectura y variedad propios de cada preset. En la vista previa, editar o regenerar un campo y conservar el contexto original. | La persona puede corregir una explicación alemana a español y guardar la misma nota sin solicitar otra traducción ni otro audio. Producción, reconocimiento y escucha presentan una pregunta resoluble, también con homógrafos. |
| 4 · Ampliación de idiomas | Publicar parejas revisadas con casos de referencia y distinguirlas de los borradores. Probar dirección por campo y contraste en escritorio, AnkiDroid y AnkiMobile. | Cada pareja publica qué variedades, lecturas y fuentes de audio tiene verificadas. La persona que revisa puede rastrear el ejemplo, la grabación y los casos pendientes. |

Para decidir si una pareja está lista, propongo empezar con **36 entradas revisadas por pareja**. Seis por grupo permiten cubrir cognados y préstamos, polisemia, morfología, construcciones y registro, grafía y lectura, y expresiones completas. Alternaría entradas con traducción fijada y entradas abiertas. Una persona bilingüe puntuaría por separado sentido, naturalidad de los ejemplos, idioma de cada campo y adecuación de la pista. Otra escucha a ciegas permitiría comprobar qué palabra, acepción o variedad enseña el audio. Separaría esos resultados por pareja y anotaría correcciones manuales, latencia y llamadas facturables por nota aceptada. Así se podrá distinguir qué mejora con un cambio de código, de preset o de fuente de pronunciación.

Con una mediana observada de 8,7 segundos por generación, guardaría los borradores revisables para poder retomar un lote interrumpido. La clave de reutilización debe incluir pareja, sentido o contexto, traducción fijada, modelo y versión del preset. Así, la respuesta de `probar una chaqueta` queda disponible para un reintento sin sustituir la de `probar la sopa`. Una vez aprobada una entrada, la edición de la pista o del ejemplo debería conservar la tarjeta y su historial de repaso.

## Reproducción y alcance

| Ejecución | Resultado |
|---|---|
| Suite del repositorio con CPython 3.10.20 | 105 aprobadas. |
| Misma suite con CPython 3.13.14 | 94 aprobadas y 11 omitidas. Las once comprueban sintaxis únicamente en la versión mínima. |
| Pruebas incluidas aquí con Anki Desktop 26.09.5 y el código instalado de AnkiConnect | 29 aprobadas, incluidas las reproducciones del cambio de audio y de las cinco entradas. |
| Variante portátil con el paquete público `anki==26.9.5` | 27 aprobadas y dos omitidas por requerir el complemento. |
| Servicios externos | Cinco generaciones de texto y tres búsquedas de títulos en Commons. El audio de las pruebas de escritura y el transporte de las pruebas de error se sustituyeron por respuestas controladas. |

El anexo es una **caracterización de la versión auditada**. Una prueba verde significa que se observó exactamente el comportamiento descrito, incluidos sus defectos. Las pruebas de la hoja de ruta deberán exigir el comportamiento corregido. El complemento se invocó dentro del proceso sobre colecciones temporales. La interfaz gráfica, la sincronización entre dispositivos, la escucha humana, la concurrencia real y la ejecución en Windows y Linux quedan pendientes. El SDK utilizado fue `openai 3.0.0`. El límite de 2.200 tokens de salida, el tiempo de espera de 45 segundos y los reintentos desactivados pertenecen a la muestra de cinco generaciones.

Desde la raíz del repositorio, estos comandos extraen el código y las cinco respuestas. La repetición de las pruebas utiliza los datos guardados. La primera preparación del entorno portátil descarga el motor de Anki como dependencia temporal. [Paquete oficial del motor de Anki](https://pypi.org/project/anki/26.9.5/)

```sh
audit_dir=$(mktemp -d)
awk '/^```python$/{p=1; next} p && /^```$/{exit} p' docs/auditoria-multilingue.md > "$audit_dir/test_auditoria.py"
awk '/^```json$/{p=1; next} p && /^```$/{exit} p' docs/auditoria-multilingue.md > "$audit_dir/muestra.json"
git worktree add --detach "$audit_dir/base" 158a618
cd "$audit_dir/base"
uv run --locked --with 'anki==26.9.5' python -m pytest -q "$audit_dir/test_auditoria.py"
```

En el Mac auditado, esta segunda ejecución usa las bibliotecas de Anki Desktop y la implementación instalada de AnkiConnect. Para identificar esa implementación, el SHA-256 de `legacy.py` era `2a5d0e47fbfbaf2f518f0eb40a26777b9db5d20a88da009735e02d3d27fd2f11`.

```sh
ANKI_AUDIT_PACKAGES=/Applications/Anki.app/Contents/Resources/app_packages \
ANKI_AUDIT_ADDON="$HOME/Library/Application Support/Anki2/addons21/2055492159" \
uv run --locked --python 3.13 python -m pytest -q "$audit_dir/test_auditoria.py"
```

Las dos ejecuciones de referencia de la suite del repositorio pueden usar entornos temporales independientes.

```sh
UV_PROJECT_ENVIRONMENT="$audit_dir/py310" uv run --locked --python 3.10 python -m pytest -q
UV_PROJECT_ENVIRONMENT="$audit_dir/py313" uv run --locked --python 3.13 python -m pytest -q
```

Para repetir solo la medición pública de cobertura, el comando siguiente vuelve a consultar Commons. Los resultados pueden cambiar al incorporarse nuevas grabaciones.

```sh
uv run --locked python - <<'PY'
import requests
from anki_vocab.audio import COMMONS_API, _normalize, _word_in_title

headers = {'User-Agent': 'anki-vocab/0.2 (compatibility audit; https://github.com/beltrixhb2/anki-vocab)'}
for qid, term in [('Q150', 'livre'), ('Q188', 'Haus'), ('Q150', 'Nouveau Livre')]:
    params = dict(action='query', format='json', list='search', srnamespace=6,
                  srlimit=50, srsearch=f'File:LL-{qid}*{term}.wav')
    reply = requests.get(COMMONS_API, params=params, headers=headers, timeout=15)
    reply.raise_for_status()
    hits = reply.json()['query']['search']
    matches = [hit for hit in hits if (w := _word_in_title(hit['title'])) and _normalize(w) == _normalize(term)]
    print(term, len(hits), len(matches))
PY
```

## Anexos ejecutables

<details>
<summary>Pruebas reproducibles de la auditoría</summary>

```python
import io
import json
import os
import sys
from html.parser import HTMLParser
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock

import httpx2
import pytest
import yaml
from jsonschema import validate
from anki_vocab import audio, authoring, cli, config, llm, notes
from anki_vocab.anki import AnkiConnect, AnkiError
from tests.conftest import NOUN, complete
from tests.test_config import _spec
from tests.test_llm import client_for, envelope, message

if packages := os.environ.get('ANKI_AUDIT_PACKAGES'):
    sys.path.append(packages)
from anki.collection import Collection
from anki.errors import CardTypeError
from anki.lang import set_lang

ROOT = Path.cwd()
EXAMPLE = ROOT / 'config.example.yaml'


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv('ANKI_VOCAB_HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('OPENAI_API_KEY', 'offline-audit')
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def cfg():
    return config.load(EXAMPLE)


@pytest.fixture
def col(tmp_path):
    set_lang('en_US')
    collection = Collection(str(tmp_path / 'audit.anki2'))
    try:
        yield collection
    finally:
        collection.close()


def install(col, cfg):
    model = col.models.new(cfg.profile.note_type)
    for name in cfg.anki_field_order:
        col.models.add_field(model, col.models.new_field(name))
    for card in cfg.note_type_cfg['cards']:
        template = col.models.new_template(card['name'])
        template['qfmt'] = config.apply_labels(card['front'], cfg.labels)
        template['afmt'] = config.apply_labels(card['back'], cfg.labels)
        col.models.add_template(model, template)
    col.models.add_dict(model)
    return col.models.by_name(cfg.profile.note_type)


def insert(col, model, cfg, entry, clip=None, deck=None):
    note = col.new_note(model)
    for key, value in notes.build_fields(entry, cfg, audio_filename=clip).items():
        note[key] = value
    col.add_note(note, col.decks.id(deck or cfg.profile.deck))
    return note


def test_cognado(cfg, col):
    model = install(col, cfg)
    fields = notes.build_fields(dict(NOUN, term_source='dormir', term_target='dormir'), cfg)
    n = col.new_note(model)
    for k, v in fields.items():
        n[k] = v
    assert fields['term_source'] == '' and int(n.fields_check()) == 1


def test_busqueda(cfg, col):
    model = install(col, cfg)
    insert(col, model, cfg, dict(NOUN, term_source='tomar'))
    insert(col, model, cfg, dict(NOUN, term_source='probar', term_target='essayer'))
    insert(col, model, cfg, dict(NOUN, term_source='barco'), deck=cfg.profile.deck + '::Antiguo')
    lookup = SimpleNamespace(find_notes=col.find_notes)
    assert all(cli.looks_duplicated(lookup, cfg, word) for word in ('mar', 'probar', 'barco', '*'))
    assert not cli.looks_duplicated(lookup, cfg, 'montaña')
    assert col.find_notes('"term_source:mar"') == []


@pytest.mark.parametrize('code,name,pos,gender,forms,verbs', [
    ('zh', 'Mandarin', '名词', '', '', ''),
    ('th', 'Thai', 'คำนาม', '', '', ''),
    ('vi', 'Vietnamese', 'danh từ', '', '', ''),
    ('ja', 'Japanese', '名詞', '', '', '過去形'),
    ('ko', 'Korean', '명사', '', '', '과거형'),
    ('tr', 'Turkish', 'isim', '', 'çoğul', 'geçmiş zaman'),
    ('fi', 'Finnish', 'substantiivi', '', 'genetiivi', 'imperfekti'),
    ('ar', 'Arabic', 'اسم', 'مذكر', 'الجمع', 'المضارع'),
    ('pl', 'Polish', 'rzeczownik', 'żeński', 'dopełniacz', 'czas przeszły'),
])
def test_plantilla(col, tmp_path, code, name, pos, gender, forms, verbs):
    def row(label):
        return [{'key': 'form', 'label': label, 'description': label}] if label else []
    spec = _spec(target_name=name, pos_enum=[pos], gender_enum=['', gender] if gender else [],
                 register_enum=[''], forms_fields=row(forms), conjugation_fields=row(verbs))
    path = tmp_path / f'es-{code}.yaml'
    path.write_text(authoring.to_yaml(path.stem, spec, 'es', code), encoding='utf-8')
    cfg = config.load(EXAMPLE, preset=str(path))
    assert 'marqueur de discours' in cfg.json_schema()['properties']['pos']['description']
    if gender and forms and verbs:
        assert install(col, cfg)
    else:
        with pytest.raises(CardTypeError, match='gender|forms|conjugation'):
            install(col, cfg)


def test_campo_renombrado(cfg, col):
    cfg.field_map['term_source'] = 'Origen'
    with pytest.raises(CardTypeError, match='term_source'):
        install(col, cfg)


def test_escucha(cfg, col):
    cfg.raw['cards'] = {'recognition': True, 'listening': True}
    model = install(col, cfg)
    silent = insert(col, model, cfg, NOUN)
    audible = insert(col, model, cfg, dict(NOUN, term_source='el piso'), 'voz.wav')
    assert silent['_card_listening'] == '1'
    assert [c.ord for c in silent.cards()] == [0, 1]
    assert [c.ord for c in audible.cards()] == [0, 1, 2]


def test_render_multilingue(cfg, col):
    model = install(col, cfg)
    samples = [
        ('el piso', 'l’étage'), ('la medida', 'das Maß'), ('el libro', 'książka'),
        ('the house', 'huset'), ('en la casa', 'talossa'), ('la luz', 'ışık'),
        ('vengo mañana', 'آتي غدًا'), ('שלום', 'hello'), ('I go', 'می\u200cروم'),
        ('el libro', 'किताब'), ('el banco', '银行'), ('el puente', '橋'),
        ('学校', 'la escuela'), ('la escritura coreana', '한글'), ('el idioma', 'ภาษา'),
        ('the horse', 'ngựa'), ('las personas', 'watu'), ('the lock', 'замо́к'),
        ('la luz', 'φως'), ('the bridge', 'мост'), ('el café', 'café'),
    ]
    for source, target in samples:
        n = insert(col, model, cfg, dict(NOUN, term_source=source, term_target=target))
        card = n.cards()[0]
        assert source in card.question() and target in card.answer()
    templates = ''.join(c[k] for c in model['tmpls'] for k in ('qfmt', 'afmt'))
    assert 'dir=' not in templates and 'lang=' not in templates


def test_notacion_literal(cfg, col):
    class Text(HTMLParser):
        def handle_data(self, data):
            visible.append(data)
    visible = []
    model = install(col, cfg)
    notation = 'place du <sujet> dans la phrase'
    rendered = insert(col, model, cfg, dict(NOUN, construction=notation)).cards()[0].answer()
    Text().feed(rendered)
    assert notation in rendered and notation not in ''.join(visible)


def test_semantica(cfg):
    wrong = dict(NOUN, term_source='esperar', term_target='espérer', definition=' ',
                 example_source='Je suis ici.', usage_note='This is an English note.', tags=[])
    data = complete(wrong, cfg.json_schema(strict=True))
    validate(data, cfg.json_schema(strict=True))
    reply = envelope(message(json.dumps(data)))
    entry = llm.generate_entry(client_for(lambda _: httpx2.Response(200, json=reply)), cfg, 'esperar', 'attendre', 'el autobús')
    assert entry['term_target'] == 'espérer' and not entry['definition'].strip() and entry['tags'] == []


@pytest.fixture
def samples():
    return json.loads(Path(__file__).with_name('muestra.json').read_text(encoding='utf-8'))


def test_muestra_guardada(samples):
    for item in samples:
        cfg = config.load(EXAMPLE, preset=item['pair'])
        entry = item['entry']
        validate(entry, cfg.json_schema())
        assert entry['term_target'] == item['pinned']
        assert notes.build_fields(entry, cfg)['term_source'] == item['front']
    de = [s['entry']['usage_note'] for s in samples if s['pair'] == 'es-de']
    assert de[0].startswith('Anrufen bedeutet') and de[1].startswith('Für „esperar')


def test_nombres_idiomas_y_yaml(tmp_path):
    spec = _spec()
    draft = authoring.to_yaml('no-de', spec, 'no', 'de')
    assert yaml.safe_load(draft)['languages']['source']['code'] is False
    spec['labels']['definition'] = 'Definición: sentido principal'
    with pytest.raises(yaml.YAMLError):
        yaml.safe_load(authoring.to_yaml('es-pl', spec, 'es', 'pl'))
    for pair in ('es-zh-Hant', 'es-pt-BR', 'sr-Latn-es'):
        with pytest.raises(config.ConfigError):
            authoring.preset_path(pair)


def test_borrador_con_config_explicita(tmp_path, monkeypatch):
    monkeypatch.setattr(authoring, 'generate_preset', lambda *args: _spec())
    assert cli.main(['--config', str(EXAMPLE), '--new-preset', 'es-zh']) == 1
    assert (tmp_path / 'home/presets/es-zh.yaml').is_file()


def test_audio_identidad(cfg, tmp_path, monkeypatch):
    responses = [MagicMock() for _ in range(3)]
    responses[0].json.return_value = {'query': {'search': [{'title': 'File:LL-Q1860 (eng)-Alice-pain.wav'}]}}
    responses[1].json.return_value = {'query': {'pages': {'1': {'imageinfo': [{'url': 'https://example.invalid/fixture.wav'}]}}}}
    responses[2].__enter__.return_value.iter_content.return_value = [b'fixture']
    fetch = MagicMock(side_effect=responses)
    monkeypatch.setattr(audio, '_get', fetch)
    assert audio.from_lingualibre('pain', tmp_path / 'clip', qid='Q150').read_bytes() == b'fixture'
    assert fetch.call_args_list[1].kwargs['params']['titles'].startswith('File:LL-Q1860 ')
    assert audio._normalize('Masse') == audio._normalize('Maße')
    assert audio._normalize('I') == audio._normalize('i')
    assert audio._normalize('İzmir') != audio._normalize('izmir')
    assert audio._normalize('café') == audio._normalize('cafe\u0301')
    assert audio._normalize('ma') != audio._normalize('má')
    assert audio._candidates('le livre', cfg.audio['strip_articles']) == ['le livre', 'livre']
    assert audio._word_in_title('File:LL-Q150 (fra)-Anne-Marie-livre.wav') == 'Marie-livre'


def test_tts_sin_lengua(cfg, tmp_path):
    speech = MagicMock()
    speech.return_value.__enter__.return_value.iter_bytes.return_value = [b'fixture']
    client = MagicMock()
    client.audio.speech.with_streaming_response.create = speech
    for code in ('fr', 'en'):
        cfg.languages['target']['code'] = code
        audio.fetch('pain', tmp_path / code, audio_cfg={**cfg.audio, 'sources': ['openai_tts']}, client=client)
    first, second = speech.call_args_list
    assert first.kwargs == second.kwargs and first.kwargs['input'] == 'pain'


def test_reintento_con_fecha():
    response = MagicMock(status_code=429, headers={'Retry-After': 'Wed, 09 Dec 2026 18:00:00 GMT'})
    with pytest.raises(ValueError):
        audio._get(MagicMock(get=lambda *args, **kwargs: response), 'https://example.invalid',
                   headers={}, timeout=1)


def test_respuesta_sin_resultado(cfg, monkeypatch):
    client = AnkiConnect()
    response = MagicMock()
    response.json.return_value = {'error': None}
    monkeypatch.setattr(client._session, 'post', lambda *args, **kwargs: response)
    payload = notes.build_note(notes.build_fields(NOUN, cfg), NOUN, cfg.profile, cfg)
    assert client.add_note(payload) is None


def test_lote_y_bom(tmp_path):
    listing = tmp_path / 'vocab.txt'
    listing.write_text('\ufeff# lista\nvela | bougie | luz | en casa\n', encoding='utf-8')
    terms = cli.parse_terms(cli.build_parser().parse_args(['-f', str(listing)]))
    assert [(t.word, t.context) for t in terms] == [('\ufeff# lista', None), ('vela', 'luz')]


def test_configuracion_local(tmp_path, monkeypatch):
    marker = 'VOCAB_AUDIT_MARKER'
    monkeypatch.delenv(marker, raising=False)
    (tmp_path / '.env').write_text(f'{marker}=local\n', encoding='utf-8')
    home = Path(os.environ['ANKI_VOCAB_HOME'])
    home.mkdir()
    (home / '.env').write_text(f'{marker}=global\n', encoding='utf-8')
    assert cli.main(['--list-presets']) == 0
    assert os.environ[marker] == 'global'
    with pytest.raises(FileNotFoundError):
        cli.main(['--dry-run', '--config', str(EXAMPLE), '-f', str(tmp_path / 'ausente.txt')])


def test_vista_previa_y_codigo_de_salida(cfg, tmp_path, monkeypatch, caplog):
    from tests.test_cli import FakeAnki
    fake = FakeAnki()
    monkeypatch.setattr(AnkiConnect, 'invoke', lambda self, a, **p: fake(a, **p))
    monkeypatch.setattr(cli, 'generate_entry', lambda *args: NOUN)
    generated = []
    def clip(text, dest, **kwargs):
        generated.append(text)
        path = dest.with_name(dest.name + '.wav')
        path.write_bytes(b'fixture')
        return path
    monkeypatch.setattr(audio, 'fetch', clip)
    local = tmp_path / 'config.yaml'
    archive = tmp_path / 'archive'
    local.write_text(yaml.safe_dump({'preset': 'es-fr', 'anki': cfg.anki, 'audio': {**cfg.audio, 'archive_dir': str(archive)}}), encoding='utf-8')
    assert cli.main(['planta', '--config', str(local), '--dry-run']) == 0
    assert len(generated) == 2 and len(list(archive.iterdir())) == 2 and not fake.media
    listing = tmp_path / 'lote.txt'
    listing.write_text('planta\nfallo\n', encoding='utf-8')
    def entry(client, cfg, word, *args):
        if word == 'fallo':
            raise llm.GenerationError('fallo inducido')
        return NOUN
    monkeypatch.setattr(cli, 'generate_entry', entry)
    assert cli.main(['-f', str(listing), '--config', str(local), '--no-audio']) == 0
    assert len(fake.notes) == 1 and 'fallo inducido' in caplog.text


def test_validar_desde_stdin(monkeypatch):
    from tests.test_cli import FakeAnki
    fake = FakeAnki()
    monkeypatch.setattr(AnkiConnect, 'invoke', lambda self, a, **p: fake(a, **p))
    seen = []
    def generate(client, cfg, word, *args):
        seen.append(word)
        return dict(NOUN, term_source=word)
    monkeypatch.setattr(cli, 'generate_entry', generate)
    monkeypatch.setattr(sys, 'stdin', io.StringIO('uno\ndos\n'))
    assert cli.main(['-f', '-', '--validate', '--no-audio', '--config', str(EXAMPLE)]) == 0
    assert seen == ['uno', 'dos'] and fake.notes == []


@pytest.fixture
def connector(col, monkeypatch):
    path = os.environ.get('ANKI_AUDIT_ADDON')
    if not path:
        pytest.skip('Requiere el complemento AnkiConnect instalado')
    package = ModuleType('audit_addon')
    package.__path__ = [path]
    monkeypatch.setitem(sys.modules, 'audit_addon', package)
    from audit_addon.legacy import Legacy
    from audit_addon.runtime import Runtime
    from audit_addon.services import Services
    owner = SimpleNamespace()
    owner.runtime = Runtime(owner)
    bridge = Legacy(owner, Services(owner.runtime, col, 'audit'))
    def invoke(self, action, **params):
        try:
            return bridge.call(action, bridge.normalize_params(action, params))
        except Exception as error:
            raise AnkiError(str(error)) from error
    monkeypatch.setattr(AnkiConnect, 'invoke', invoke)


def test_ankiconnect_real(connector, col, cfg, monkeypatch, caplog):
    base = ['--config', str(EXAMPLE)]
    assert cli.main(base + ['--init']) == 0
    assert cli.main(base + ['--init', '--preset', 'es-de']) == 0
    template = col.models.by_name(cfg.profile.note_type)['tmpls'][0]['afmt']
    assert 'Exemple' in template and 'Beispiel' not in template
    current = dict(NOUN, term_source='alquilar', term_target='louer', example_target='Je loue un vélo.')
    monkeypatch.setattr(cli, 'generate_entry', lambda *args: current)
    def clip(text, dest, **kwargs):
        path = dest.with_name(dest.name + '.wav')
        path.write_bytes(text.encode())
        return path
    monkeypatch.setattr(audio, 'fetch', clip)
    assert cli.main(base + ['alquilar']) == 0
    old = col.get_note(col.find_notes('')[0])
    filename = old['example_audio'][len('[sound:'):-1]
    media = Path(col.media.dir()) / filename
    assert media.read_bytes().decode() == 'Je loue un vélo.'
    current.update(term_source='arrendar', example_target='Nous louons la maison.')
    monkeypatch.setattr('builtins.input', lambda _: 'n')
    assert cli.main(base + ['arrendar', '--validate']) == 0
    assert col.note_count() == 1 and media.read_bytes().decode() == 'Nous louons la maison.'
    assert col.get_note(old.id)['example_target'] == 'Je loue un vélo.'
    current.update(term_source='alquilar', term_target='prendre en location')
    assert cli.main(base + ['alquilar', '--force', '--no-audio']) == 1
    assert 'duplicate' in caplog.text and col.note_count() == 1
    current.update(term_source='dormir', term_target='dormir')
    assert cli.main(base + ['dormir', '--no-audio']) == 0
    assert 'empty' in caplog.text and col.note_count() == 1


def test_cinco_entradas(connector, col, tmp_path, monkeypatch, samples):
    raw = yaml.safe_load(EXAMPLE.read_text(encoding='utf-8'))
    raw['anki']['profiles'] = {
        p: {'deck': p, 'note_type': p, 'preset': 'es-' + p} for p in ('fr', 'de')
    }
    cfgfile = tmp_path / 'perfiles.yaml'
    cfgfile.write_text(yaml.safe_dump(raw), encoding='utf-8')
    base = ['--config', str(cfgfile)]
    for p in ('fr', 'de'):
        assert cli.main(base + ['--profile', p, '--init']) == 0
    for item in samples:
        monkeypatch.setattr(cli, 'generate_entry', lambda *args: item['entry'])
        p = item['pair'].split('-')[1]
        assert cli.main(base + ['--profile', p, item['word'], '-t', item['pinned'],
                                '-c', item['context'], '--no-audio']) == 0
    stored = {col.get_note(n)['term_target'] for n in col.find_notes('')}
    assert stored == {'essayer', 'anrufen', 'warten'}
```

</details>

<details>
<summary>Cinco entradas reales, con las opciones y el resultado de la generación</summary>

```json
[
  {
    "pair": "es-fr",
    "word": "dormir",
    "context": "acción de descansar por la noche",
    "pinned": "dormir",
    "entry": {
      "term_source": "dormir",
      "sense_hint": "acción nocturna",
      "term_target": "dormir",
      "ipa": "/dɔʁ.miʁ/",
      "pos": "verbe",
      "definition": "Être plongé dans le sommeil, généralement pendant la nuit, pour se reposer.",
      "usage_note": "Se usa para hablar del hecho de estar dormido o de ir a descansar; «s’endormir» significa empezar a dormir.",
      "example_target": "Je dors généralement huit heures par nuit.",
      "example_source": "Normalmente duermo ocho horas por noche.",
      "example_2_target": "Les enfants dorment déjà.",
      "example_2_source": "Los niños ya están durmiendo.",
      "synonyms": [],
      "antonyms": [
        "être éveillé"
      ],
      "conjugation": {
        "auxiliaire": "avoir",
        "participe_passé": "dormi",
        "je": "dors",
        "tu": "dors",
        "il_elle_on": "dort",
        "nous": "dormons",
        "vous": "dormez",
        "ils_elles": "dorment",
        "futur_je": "dormirai",
        "subjonctif_je": "dorme"
      },
      "tags": [
        "tema::tiempo"
      ]
    },
    "front": "",
    "seconds": 11.1
  },
  {
    "pair": "es-fr",
    "word": "probar",
    "context": "una prenda en una tienda",
    "pinned": "essayer",
    "entry": {
      "term_source": "probar",
      "sense_hint": "una prenda",
      "term_target": "essayer",
      "ipa": "/e.se.je/",
      "pos": "verbe",
      "definition": "Mettre un vêtement ou une paire de chaussures pour vérifier la taille, la coupe ou l’aspect ; tenter de faire quelque chose.",
      "construction": "essayer qqch ; essayer de + infinitif",
      "usage_note": "En una tienda, se usa con una prenda o unos zapatos: essayer une robe, essayer des chaussures. Para decir «probar a hacer algo», se usa essayer de + infinitivo.",
      "example_target": "Je voudrais essayer cette veste, s’il vous plaît.",
      "example_source": "Quisiera probarme esta chaqueta, por favor.",
      "example_2_target": "J’essaie de comprendre ce problème.",
      "example_2_source": "Intento comprender este problema.",
      "synonyms": [],
      "antonyms": [],
      "conjugation": {
        "auxiliaire": "avoir",
        "participe_passé": "essayé",
        "je": "essaie",
        "tu": "essaies",
        "il_elle_on": "essaie",
        "nous": "essayons",
        "vous": "essayez",
        "ils_elles": "essaient",
        "futur_je": "essaierai",
        "subjonctif_je": "essaie"
      },
      "tags": [
        "tema::ropa",
        "tema::compras"
      ]
    },
    "front": "probar",
    "seconds": 9.8
  },
  {
    "pair": "es-fr",
    "word": "probar",
    "context": "un plato para saber cómo sabe",
    "pinned": "goûter",
    "entry": {
      "term_source": "probar",
      "sense_hint": "un plato",
      "term_target": "goûter",
      "ipa": "/ɡute/",
      "pos": "verbe",
      "definition": "Mettre un aliment ou une boisson en bouche pour en apprécier la saveur.",
      "construction": "goûter qqch",
      "usage_note": "En este sentido, «probar» se traduce por «goûter»; para «probar» en el sentido de intentar algo, se usa «essayer».",
      "example_target": "Je goûte le plat pour vérifier s’il est assez salé.",
      "example_source": "Pruebo el plato para comprobar si está suficientemente salado.",
      "example_2_target": "Tu veux goûter cette soupe ?",
      "example_2_source": "¿Quieres probar esta sopa?",
      "synonyms": [
        "déguster"
      ],
      "antonyms": [],
      "conjugation": {
        "auxiliaire": "avoir",
        "participe_passé": "goûté",
        "je": "goûte",
        "tu": "goûtes",
        "il_elle_on": "goûte",
        "nous": "goûtons",
        "vous": "goûtez",
        "ils_elles": "goûtent",
        "futur_je": "goûterai",
        "subjonctif_je": "goûte"
      },
      "tags": [
        "tema::alimentación",
        "tema::cocina"
      ]
    },
    "front": "probar",
    "seconds": 8.7
  },
  {
    "pair": "es-de",
    "word": "llamar por teléfono",
    "context": "contactar con una persona por teléfono",
    "pinned": "anrufen",
    "entry": {
      "term_source": "llamar por teléfono",
      "sense_hint": "contactar por teléfono",
      "term_target": "anrufen",
      "ipa": "/ˈanˌʁuːfn̩/",
      "pos": "Verb",
      "definition": "jemanden telefonisch kontaktieren",
      "construction": "jemanden + Akkusativ anrufen",
      "usage_note": "Anrufen bedeutet, eine Person telefonisch zu kontaktieren. Es steht mit dem Akkusativ; für die allgemeine Tätigkeit „telefonieren“ verwendet man nicht anrufen.",
      "example_target": "Ich rufe dich heute Abend an.",
      "example_source": "Te llamo por teléfono esta noche.",
      "example_2_target": "Sie hat sofort den Arzt angerufen.",
      "example_2_source": "Ella llamó inmediatamente al médico.",
      "synonyms": [],
      "antonyms": [],
      "conjugation": {
        "hilfsverb": "haben",
        "partizip_ii": "angerufen",
        "ich": "rufe an",
        "du": "rufst an",
        "er_sie_es": "ruft an",
        "wir": "rufen an",
        "ihr": "ruft an",
        "sie_Sie": "rufen an",
        "praeteritum_ich": "rief an"
      },
      "tags": [
        "tema::comunicación"
      ]
    },
    "front": "llamar por teléfono",
    "seconds": 8.0
  },
  {
    "pair": "es-de",
    "word": "esperar",
    "context": "esperar el autobús en la parada",
    "pinned": "warten",
    "entry": {
      "term_source": "esperar",
      "sense_hint": "autobús, parada",
      "term_target": "warten",
      "ipa": "/ˈvaʁtən/",
      "pos": "Verb",
      "definition": "Nicht sofort weitergehen oder handeln, weil man auf eine Person, ein Verkehrsmittel oder etwas anderes wartet.",
      "construction": "warten auf + Akkusativ",
      "usage_note": "Für „esperar algo o a alguien“ verwendet man im Deutschen meist „auf etwas oder jemanden warten“. „Erwarten“ bedeutet dagegen, dass man mit etwas rechnet oder etwas voraussieht.",
      "example_target": "Ich warte an der Haltestelle auf den Bus.",
      "example_source": "Espero el autobús en la parada.",
      "example_2_target": "Sie wartet noch auf eine Antwort.",
      "example_2_source": "Ella todavía espera una respuesta.",
      "synonyms": [],
      "antonyms": [],
      "conjugation": {
        "hilfsverb": "haben",
        "partizip_ii": "gewartet",
        "ich": "warte",
        "du": "wartest",
        "er_sie_es": "wartet",
        "wir": "warten",
        "ihr": "wartet",
        "sie_Sie": "warten",
        "praeteritum_ich": "wartete"
      },
      "tags": [
        "tema::transporte"
      ]
    },
    "front": "esperar",
    "seconds": 7.1
  }
]
```

</details>
