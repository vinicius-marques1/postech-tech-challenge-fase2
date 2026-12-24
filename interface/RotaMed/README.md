# RotaMed

Planejamento de entregas médicas em React e Leaflet com a API FastAPI, o algoritmo genético e o serviço Gemini do projeto. A interface compilada está incluída. Para usar a demonstração, basta ter Python 3.11 ou 3.12 e internet para instalar as dependências.

## Executar

Extraia o ZIP e abra o terminal na pasta que contém app.py.

```sh
python -m pip install -r requirements.txt
python app.py
```

Abra [http://127.0.0.1:3000](http://127.0.0.1:3000). No macOS ou Linux, use python3 se necessário. Para isolar as dependências, antes dos comandos crie um ambiente com `python -m venv .venv` e ative-o com `.venv\Scripts\activate.bat` no Prompt de Comando do Windows ou `source .venv/bin/activate` no Linux/macOS. Encerre com Ctrl+C.

## Demonstração em um minuto

1. A tela abre com um resultado já calculado pelo backend. O exemplo usa o Hospital das Clínicas como depósito, nove destinos da amostra de São Paulo e três veículos, com cargas e capacidades ilustrativas.
2. Clique em **Otimizar rotas** para executar o algoritmo no FastAPI. A configuração inicial tem 36 indivíduos, 48 gerações e semente 7. O plano inclui a volta ao depósito.
3. Clique no veículo para filtrar o mapa e a tabela. Clique em uma entrega para ver a parada no mapa. O número indica a ordem dentro da rota e o ícone vermelho marca a prioridade crítica.
4. Em **Editar plano**, altere cargas, prioridades, veículos ou coordenadas em graus decimais. Use **Salvar e otimizar**. A demonstração mantém as edições apenas na aba atual. Recarregar restaura o exemplo. Para testar os alertas, reduza a capacidade de todos os veículos para 10 kg.
5. Com o Gemini configurado, abra **Assistente IA** e pergunte “Qual veículo percorre a maior distância?”. Também há instruções por veículo, relatório diário do plano e sugestões. Cada pergunta envia o resultado ativo e o texto da pergunta. O histórico aparece na tela até o próximo cálculo ou recarregamento.

## Ativar o Gemini (opcional)

Copie `.env.example` para `.env` na pasta de app.py. Preencha GEMINI_API_KEY depois do sinal de igual, salve e reinicie o Python. Se necessário, defina GEMINI_MODEL com um modelo compatível com sua conta. Confira [a configuração da API](http://127.0.0.1:3000/health). O campo llm_configurado indica se a chave foi encontrada. Uma pergunta no chat testa o acesso ao modelo.

Mantenha a chave apenas no servidor. Não a inclua em arquivos do React, variáveis VITE_, commits ou no ZIP. Para a demonstração, use dados fictícios. Ao acionar a IA, o servidor envia informações do plano ao provedor. O uso pode consumir a cota da sua conta. O servidor é para uso local, sem autenticação.

## Mapa e distâncias

O mapa usa coordenadas reais. Os traçados viários da sequência de exemplo foram obtidos com [OSRM](https://project-osrm.org/). Para outras sequências ou coordenadas, linhas tracejadas ligam as paradas diretamente. As distâncias vêm da API e são estimativas por Haversine com fator viário de 1,25. Os traçados servem para visualizar o plano. Para dirigir, confirme o percurso em um navegador GPS.

O recorte inicial de São Paulo está incluído. Ampliações maiores ou regiões fora do recorte consultam os mapas online do OpenStreetMap. Dados © [colaboradores do OpenStreetMap](https://www.openstreetmap.org/copyright), licença ODbL. Cartografia local gerada a partir de [OpenFreeMap](https://openfreemap.org/) e © [OpenMapTiles](https://openmaptiles.org/). Rótulos e geometrias derivados desses dados ficam disponíveis no código em frontend/src/labels.json e vias.json sob ODbL.

## Alterar o React

Use Node.js 22.12+ e o servidor Python em execução. Em um segundo terminal, execute na pasta frontend os comandos `npm ci` e `npm run dev`. O Vite encaminha /api e /health para a porta 3000. Após editar o código, rode `npm run build` para atualizar frontend/dist. A API está documentada em [Swagger](http://127.0.0.1:3000/docs).
