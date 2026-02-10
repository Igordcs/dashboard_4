import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import folium
from streamlit_folium import st_folium
import random

st.set_page_config(
    page_title="Dashboard de Performance Logística",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded"
)

@st.cache_data
def load_data():
    df = pd.read_csv("FCD_logistica.csv", sep=";")
    df['data_pedido'] = pd.to_datetime(df['data_pedido'], format='%d/%m/%Y')
    df['data_entrega'] = pd.to_datetime(df['data_entrega'], format='%d/%m/%Y')
    df['atraso_dias'] = df['prazo_real_dias'] - df['prazo_estimado_dias']
    df['no_prazo'] = df['atraso_dias'] <= 0
    df['mes_pedido'] = df['data_pedido'].dt.to_period('M').astype(str)
    df['ano_pedido'] = df['data_pedido'].dt.year
    
    return df

@st.cache_data
def get_coordenadas_cidades():
    """Retorna coordenadas aproximadas das principais cidades brasileiras"""
    coordenadas = {
        'São Paulo': (-23.5505, -46.6333),
        'Rio de Janeiro': (-22.9068, -43.1729),
        'Belo Horizonte': (-19.9167, -43.9345),
        'Salvador': (-12.9714, -38.5014),
        'Brasília': (-15.7975, -47.8919),
        'Curitiba': (-25.4284, -49.2733),
        'Fortaleza': (-3.7172, -38.5433),
        'Recife': (-8.0476, -34.8770),
        'Porto Alegre': (-30.0346, -51.2177),
        'Manaus': (-3.1190, -60.0217),
        'Belém': (-1.4558, -48.5044),
        'Goiânia': (-16.6869, -49.2648),
        'Campinas': (-22.9099, -47.0626),
        'São Luís': (-2.5307, -44.3068),
        'Santos': (-23.9618, -46.3322),
        'Florianópolis': (-27.5954, -48.5480),
        'Vitória': (-20.3155, -40.3128),
        'Natal': (-5.7945, -35.2110),
        'João Pessoa': (-7.1195, -34.8450),
        'Teresina': (-5.0892, -42.8019),
        'Maceió': (-9.6658, -35.7350),
        'Aracaju': (-10.9472, -37.0731),
        'Campo Grande': (-20.4697, -54.6201),
        'Cuiabá': (-15.6014, -56.0979),
    }
    return coordenadas

def gerar_coordenada_aleatoria(cidade, seed_value=42):
    random.seed(hash(cidade) + seed_value)
    lat = random.uniform(-30.0, -8.0)
    lon = random.uniform(-56.0, -42.0)
    return (lat, lon)

def criar_mapa_brasil(df_rotas, top_n=50):    
    mapa = folium.Map(
        location=[-15.7801, -47.9292],  # Centro do Brasil
        zoom_start=4,
        tiles='OpenStreetMap'
    )
    
    coordenadas_conhecidas = get_coordenadas_cidades()
    coordenadas = coordenadas_conhecidas.copy()
    
    # Agregar dados por rota
    rotas_agregadas = df_rotas.groupby(['cidade_origem', 'cidade_destino']).agg({
        'pedido_id': 'count',
        'custo_transporte': 'sum'
    }).reset_index()
    rotas_agregadas.columns = ['origem', 'destino', 'quantidade', 'custo_total']
    rotas_agregadas = rotas_agregadas.nlargest(top_n, 'quantidade')
    
    if rotas_agregadas.empty:
        return mapa
    
    # Gerar coordenadas para cidades desconhecidas
    todas_cidades = set(rotas_agregadas['origem'].unique()) | set(rotas_agregadas['destino'].unique())
    for cidade in todas_cidades:
        if cidade not in coordenadas:
            coordenadas[cidade] = gerar_coordenada_aleatoria(cidade)
    
    cidades_envolvidas = todas_cidades
    
    # Calcular estatísticas por cidade
    origem_stats = df_rotas[df_rotas['cidade_origem'].isin(cidades_envolvidas)].groupby('cidade_origem').agg({
        'pedido_id': 'count',
        'custo_transporte': 'sum'
    }).to_dict()
    
    destino_stats = df_rotas[df_rotas['cidade_destino'].isin(cidades_envolvidas)].groupby('cidade_destino').agg({
        'pedido_id': 'count',
        'custo_transporte': 'sum'
    }).to_dict()
    
    # Adicionar marcadores
    for cidade in cidades_envolvidas:
        lat, lon = coordenadas[cidade]
        
        saidas = origem_stats['pedido_id'].get(cidade, 0)
        entradas = destino_stats['pedido_id'].get(cidade, 0)
        total = saidas + entradas
        
        # Verificar se é cidade conhecida ou fictícia
        cidade_tipo = "🏙️ Capital" if cidade in coordenadas_conhecidas else "📍 Cidade"
        
        # Determinar cor e tamanho do marcador baseado no volume
        if total > 1000:
            cor = 'red'
            radius = 15
        elif total > 500:
            cor = 'orange'
            radius = 12
        elif total > 100:
            cor = 'blue'
            radius = 10
        else:
            cor = 'green'
            radius = 8
        
        # popup com informações
        popup_html = f"""
            <div style="font-family: Arial; font-size: 12px;">
                <b>{cidade}</b> {cidade_tipo}<br>
                📤 Saídas: {saidas}<br>
                📥 Entradas: {entradas}<br>
                📦 Total: {total}
            </div>
        """
        
        folium.CircleMarker(
            location=[lat, lon],
            radius=radius,
            popup=folium.Popup(popup_html, max_width=250),
            color=cor,
            fill=True,
            fillColor=cor,
            fillOpacity=0.6,
            weight=2
        ).add_to(mapa)
    
    # linhas para as rotas
    max_quantidade = rotas_agregadas['quantidade'].max()
    
    for _, rota in rotas_agregadas.iterrows():
        origem = rota['origem']
        destino = rota['destino']
        
        origem_coord = coordenadas[origem]
        destino_coord = coordenadas[destino]
        
        peso = 1 + (rota['quantidade'] / max_quantidade) * 5
        
        # cor baseada no custo médio
        custo_medio = rota['custo_total'] / rota['quantidade']
        if custo_medio > 200:
            cor_linha = '#d62728'
        elif custo_medio > 150:
            cor_linha = '#ff7f0e'
        else:
            cor_linha = '#2ca02c'
        
        # popup para a rota
        popup_html = f"""
            <div style="font-family: Arial; font-size: 11px;">
                <b>{origem} → {destino}</b><br>
                📦 Entregas: {rota['quantidade']}<br>
                💰 Custo Total: R$ {rota['custo_total']:,.2f}<br>
                📊 Custo Médio: R$ {custo_medio:.2f}
            </div>
        """
        
        folium.PolyLine(
            locations=[origem_coord, destino_coord],
            weight=peso,
            color=cor_linha,
            opacity=0.6,
            popup=folium.Popup(popup_html, max_width=250)
        ).add_to(mapa)
    
    # Adicionar legenda
    legenda_html = """
    <div style="position: fixed; 
                bottom: 50px; right: 50px; 
                background-color: white; 
                border: 2px solid grey; 
                border-radius: 5px;
                padding: 10px;
                font-family: Arial;
                font-size: 12px;
                color: #333;
                z-index: 9999;">
        <b>Legenda:</b><br>
        <b>Cidades:</b><br>
        🔴 Vermelho: > 1000 entregas<br>
        🟠 Laranja: 500-1000 entregas<br>
        🔵 Azul: 100-500 entregas<br>
        🟢 Verde: < 100 entregas<br>
        <br>
        <b>Rotas (custo médio):</b><br>
        <span style="color: #d62728;">━━</span> > R$ 200<br>
        <span style="color: #ff7f0e;">━━</span> R$ 150-200<br>
        <span style="color: #2ca02c;">━━</span> < R$ 150<br>
    </div>
    """
    mapa.get_root().html.add_child(folium.Element(legenda_html))
    
    return mapa

st.title("🚚 Dashboard de Performance Logística")
st.markdown("Sistema de monitoramento e análise de eficiência das entregas")
st.markdown("---")

# Carregar dados 
df = load_data()

# Sidebar - Navegação
st.sidebar.title("Navegação")

secao = st.sidebar.radio(
    "Ir para:",
    options=[
        "Visão Geral",
        "Performance por Transportadora",
        "Mapa de Fluxos",
        "Análise de Custos",
        "Tabela de Entregas"
    ],
    label_visibility="collapsed"
)

st.sidebar.markdown("---")

# Filtros 
st.subheader("🔍 Filtros")

col_filtro1, col_filtro2, col_filtro3, col_filtro4 = st.columns(4)

transportadoras = sorted(df["transportadora"].dropna().unique())
cidades_origem = sorted(df["cidade_origem"].dropna().unique())
cidades_destino = sorted(df["cidade_destino"].dropna().unique())
status_options = sorted(df["status_entrega"].dropna().unique())

# filtro de transportadora
with col_filtro1:
    transportadora_selecionada = st.multiselect(
        "Transportadoras:",
        options=transportadoras,
        default=transportadoras,
        help="Filtre por uma ou mais transportadoras"
    )

# filtro de origem
with col_filtro2:
    origem_selecionada = st.multiselect(
        "Cidades de Origem:",
        options=cidades_origem,
        default=cidades_origem,
        help="Filtre por uma ou mais cidades de origem"
    )

# filtro de destino
with col_filtro3:
    destino_selecionado = st.multiselect(
        "Cidades de Destino:",
        options=cidades_destino,
        default=cidades_destino,
        help="Filtre por uma ou mais cidades de destino"
    )

# filtro de status
with col_filtro4:
    status_selecionado = st.multiselect(
        "Status da Entrega:",
        options=status_options,
        default=status_options,
        help="Filtre por status da entrega"
    )


# filtro de data
col_data1, col_data2 = st.columns(2)
with col_data1:
    data_inicio = st.date_input(
        "Data Inicial:",
        value=df['data_pedido'].min(),
        min_value=df['data_pedido'].min(),
        max_value=df['data_pedido'].max(),
        help="Selecione a data inicial"
    )

with col_data2:
    data_fim = st.date_input(
        "Data Final:",
        value=df['data_pedido'].max(),
        min_value=df['data_pedido'].min(),
        max_value=df['data_pedido'].max(),
        help="Selecione a data final"
    )

st.markdown("---")

df_filtrado = df[
    (df['transportadora'].isin(transportadora_selecionada)) &
    (df['cidade_origem'].isin(origem_selecionada)) &
    (df['cidade_destino'].isin(destino_selecionado)) &
    (df['status_entrega'].isin(status_selecionado)) &
    (df['data_pedido'] >= pd.to_datetime(data_inicio)) &
    (df['data_pedido'] <= pd.to_datetime(data_fim))
]

# verificar se há dados após filtros
if df_filtrado.empty:
    st.warning("⚠️ Nenhum dado encontrado com os filtros selecionados. Por favor, ajuste os filtros.")
    st.stop()

# ============================================================================
# SEÇÃO: VISÃO GERAL
# ============================================================================
if secao == "Visão Geral":
    st.header("📊 Visão Geral da Performance Logística")
    
    # KPIs principais
    col1, col2, col3, col4 = st.columns(4)
    
    # KPI 1: Entregas no Prazo
    total_entregas = len(df_filtrado)
    entregas_no_prazo = df_filtrado['no_prazo'].sum()
    percentual_no_prazo = (entregas_no_prazo / total_entregas * 100) if total_entregas > 0 else 0
    
    with col1:
        st.metric(
            label="📦 Total de Entregas",
            value=f"{total_entregas:,}".replace(",", ".")
        )
    
    with col2:
        cor_kpi = "🟢" if percentual_no_prazo >= 80 else "🟡" if percentual_no_prazo >= 60 else "🔴"
        st.metric(
            label=f"{cor_kpi} Entregas no Prazo",
            value=f"{percentual_no_prazo:.1f}%",
            delta=f"{entregas_no_prazo} de {total_entregas}"
        )
    
    with col3:
        tempo_medio = df_filtrado['prazo_real_dias'].mean()
        st.metric(
            label="⏱️ Tempo Médio de Entrega",
            value=f"{tempo_medio:.1f} dias"
        )
    
    with col4:
        custo_total = df_filtrado['custo_transporte'].sum()
        st.metric(
            label="💰 Custo Total de Transporte",
            value=f"R$ {custo_total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
    
    st.markdown("---")
    
    # Gráfico de medidor - Entregas no Prazo
    col_gauge1, col_gauge2 = st.columns(2)
    
    with col_gauge1:
        st.subheader("📈 Percentual de Entregas no Prazo")
        
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=percentual_no_prazo,
            domain={'x': [0, 1], 'y': [0, 1]},
            title={'text': "% no Prazo", 'font': {'size': 20}},
            delta={'reference': 80, 'increasing': {'color': "green"}},
            gauge={
                'axis': {'range': [None, 100], 'tickwidth': 1, 'tickcolor': "darkblue"},
                'bar': {'color': "darkblue"},
                'bgcolor': "white",
                'borderwidth': 2,
                'bordercolor': "gray",
                'steps': [
                    {'range': [0, 60], 'color': '#ffcccc'},
                    {'range': [60, 80], 'color': '#ffffcc'},
                    {'range': [80, 100], 'color': '#ccffcc'}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': 80
                }
            }
        ))
        
        fig_gauge.update_layout(
            height=300,
            margin=dict(l=20, r=20, t=50, b=20)
        )
        
        st.plotly_chart(fig_gauge, use_container_width=True)
    
    with col_gauge2:
        st.subheader("📊 Distribuição de Status de Entrega")
        
        status_counts = df_filtrado['status_entrega'].value_counts()
        
        fig_status = px.pie(
            values=status_counts.values,
            names=status_counts.index,
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        
        fig_status.update_traces(
            textposition='inside',
            textinfo='percent+label',
            hovertemplate='<b>%{label}</b><br>Quantidade: %{value}<br>Percentual: %{percent}<extra></extra>'
        )
        
        fig_status.update_layout(
            height=300,
            margin=dict(l=20, r=20, t=50, b=20),
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5)
        )
        
        st.plotly_chart(fig_status, use_container_width=True)
    
    st.markdown("---")
    
    # Evolução temporal
    col_temp1, col_temp2 = st.columns(2)
    
    with col_temp1:
        st.subheader("📅 Evolução de Entregas por Mês")
        
        entregas_por_mes = df_filtrado.groupby('mes_pedido').size().reset_index(name='quantidade')
        
        fig_evolucao = px.line(
            entregas_por_mes,
            x='mes_pedido',
            y='quantidade',
            markers=True,
            title="Quantidade de Entregas ao Longo do Tempo"
        )
        
        fig_evolucao.update_traces(
            line_color='#1f77b4',
            marker=dict(size=8),
            hovertemplate='<b>Mês:</b> %{x}<br><b>Entregas:</b> %{y}<extra></extra>'
        )
        
        fig_evolucao.update_layout(
            xaxis_title="Mês",
            yaxis_title="Quantidade de Entregas",
            hovermode='x unified',
            height=400
        )
        
        st.plotly_chart(fig_evolucao, use_container_width=True)
    
    with col_temp2:
        st.subheader("💵 Evolução de Custos por Mês")
        
        custos_por_mes = df_filtrado.groupby('mes_pedido')['custo_transporte'].sum().reset_index()
        
        fig_custos = px.bar(
            custos_por_mes,
            x='mes_pedido',
            y='custo_transporte',
            title="Custo Total de Transporte ao Longo do Tempo"
        )
        
        fig_custos.update_traces(
            marker_color='#2ca02c',
            hovertemplate='<b>Mês:</b> %{x}<br><b>Custo:</b> R$ %{y:,.2f}<extra></extra>'
        )
        
        fig_custos.update_layout(
            xaxis_title="Mês",
            yaxis_title="Custo de Transporte (R$)",
            hovermode='x unified',
            height=400
        )
        
        st.plotly_chart(fig_custos, use_container_width=True)

# ============================================================================
# SEÇÃO: PERFORMANCE POR TRANSPORTADORA
# ============================================================================
elif secao == "Performance por Transportadora":
    st.header("🚛 Performance por Transportadora")
    
    # Métricas por transportadora
    perf_transportadora = df_filtrado.groupby('transportadora').agg({
        'pedido_id': 'count',
        'prazo_real_dias': 'mean',
        'no_prazo': lambda x: (x.sum() / len(x) * 100),
        'custo_transporte': 'sum',
        'atraso_dias': 'mean'
    }).reset_index()
    
    perf_transportadora.columns = ['Transportadora', 'Total_Entregas', 'Tempo_Medio_Dias', 
                                     'Percentual_No_Prazo', 'Custo_Total', 'Atraso_Medio_Dias']
    
    perf_transportadora = perf_transportadora.sort_values('Percentual_No_Prazo', ascending=False)
    
    # Gráfico de tempo médio de entrega por transportadora
    st.subheader("⏱️ Tempo Médio de Entrega por Transportadora")
    
    fig_tempo = px.bar(
        perf_transportadora,
        x='Transportadora',
        y='Tempo_Medio_Dias',
        color='Tempo_Medio_Dias',
        color_continuous_scale=['green', 'yellow', 'red'],
        text='Tempo_Medio_Dias',
        title="Comparação de Tempo Médio de Entrega"
    )
    
    fig_tempo.update_traces(
        texttemplate='%{text:.1f} dias',
        textposition='outside',
        hovertemplate='<b>%{x}</b><br>Tempo Médio: %{y:.1f} dias<extra></extra>'
    )
    
    fig_tempo.update_layout(
        xaxis_title="Transportadora",
        yaxis_title="Tempo Médio (dias)",
        height=400,
        showlegend=False
    )
    
    st.plotly_chart(fig_tempo, use_container_width=True)
    
    st.markdown("---")
    
    # Comparação de performance
    col_perf1, col_perf2 = st.columns(2)
    
    with col_perf1:
        st.subheader("✅ Percentual de Entregas no Prazo")
        
        fig_prazo = px.bar(
            perf_transportadora,
            x='Transportadora',
            y='Percentual_No_Prazo',
            color='Percentual_No_Prazo',
            color_continuous_scale=['red', 'yellow', 'green'],
            text='Percentual_No_Prazo',
            title="Eficiência por Transportadora"
        )
        
        fig_prazo.update_traces(
            texttemplate='%{text:.1f}%',
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>No Prazo: %{y:.1f}%<extra></extra>'
        )
        
        fig_prazo.update_layout(
            xaxis_title="Transportadora",
            yaxis_title="% no Prazo",
            height=400,
            showlegend=False,
            yaxis=dict(range=[0, 100])
        )
        
        st.plotly_chart(fig_prazo, use_container_width=True)
    
    with col_perf2:
        st.subheader("💰 Custo Total por Transportadora")
        
        fig_custo = px.bar(
            perf_transportadora,
            x='Transportadora',
            y='Custo_Total',
            color='Custo_Total',
            color_continuous_scale='Blues',
            text='Custo_Total',
            title="Comparação de Custos Totais"
        )
        
        fig_custo.update_traces(
            texttemplate='R$ %{text:,.0f}',
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>Custo Total: R$ %{y:,.2f}<extra></extra>'
        )
        
        fig_custo.update_layout(
            xaxis_title="Transportadora",
            yaxis_title="Custo Total (R$)",
            height=400,
            showlegend=False
        )
        
        st.plotly_chart(fig_custo, use_container_width=True)
    
    st.markdown("---")
    
    # Tabela de resumo
    st.subheader("📋 Resumo Detalhado por Transportadora")
    
    # Formatar a tabela
    perf_display = perf_transportadora.copy()
    perf_display['Tempo_Medio_Dias'] = perf_display['Tempo_Medio_Dias'].round(1)
    perf_display['Percentual_No_Prazo'] = perf_display['Percentual_No_Prazo'].round(1).astype(str) + '%'
    perf_display['Custo_Total'] = 'R$ ' + perf_display['Custo_Total'].apply(lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    perf_display['Atraso_Medio_Dias'] = perf_display['Atraso_Medio_Dias'].round(1)
    
    perf_display = perf_display.rename(columns={
        'Transportadora': 'Transportadora',
        'Total_Entregas': 'Total de Entregas',
        'Tempo_Medio_Dias': 'Tempo Médio (dias)',
        'Percentual_No_Prazo': '% no Prazo',
        'Custo_Total': 'Custo Total',
        'Atraso_Medio_Dias': 'Atraso Médio (dias)'
    })
    
    st.dataframe(perf_display, use_container_width=True, hide_index=True)

# ============================================================================
# SEÇÃO: MAPA DE FLUXOS
# ============================================================================
elif secao == "Mapa de Fluxos":
    st.header("🗺️ Mapa Interativo de Fluxos Logísticos")
    
    st.info("ℹ️ Esta seção mostra os fluxos de origem-destino com maior volume de entregas e custos.")
    
    # Mapa do Brasil
    st.subheader("🇧🇷 Mapa do Brasil - Rotas de Entrega")
    
    col_mapa_config1, col_mapa_config2 = st.columns(2)
    
    with col_mapa_config1:
        top_rotas_mapa = st.slider(
            "Número de rotas a exibir no mapa:",
            min_value=10,
            max_value=100,
            value=50,
            step=10,
            help="Selecione quantas rotas principais deseja visualizar no mapa"
        )
    
    with col_mapa_config2:
        st.info("🔍 Clique nos marcadores e linhas do mapa para ver detalhes das cidades e rotas.")
    
    mapa_brasil = criar_mapa_brasil(df_filtrado, top_n=top_rotas_mapa)
    st_folium(mapa_brasil, width=1400, height=600)
    
    st.markdown("---")
    
    # Agregar dados por rota (origem-destino)
    fluxos = df_filtrado.groupby(['cidade_origem', 'cidade_destino']).agg({
        'pedido_id': 'count',
        'custo_transporte': 'sum',
        'prazo_real_dias': 'mean',
        'no_prazo': lambda x: (x.sum() / len(x) * 100)
    }).reset_index()
    
    fluxos.columns = ['Origem', 'Destino', 'Quantidade_Entregas', 'Custo_Total', 
                      'Tempo_Medio', 'Percentual_No_Prazo']
    
    fluxos = fluxos.sort_values('Quantidade_Entregas', ascending=False)
    
    # Top rotas
    col_top1, col_top2 = st.columns(2)
    
    with col_top1:
        st.subheader("🔝 Top 10 Rotas por Volume")
        
        top_rotas = fluxos.head(10).copy()
        top_rotas['Rota'] = top_rotas['Origem'] + ' → ' + top_rotas['Destino']
        
        fig_top_rotas = px.bar(
            top_rotas,
            x='Quantidade_Entregas',
            y='Rota',
            orientation='h',
            color='Quantidade_Entregas',
            color_continuous_scale='Blues',
            text='Quantidade_Entregas',
            title="Rotas com Maior Volume de Entregas"
        )
        
        fig_top_rotas.update_traces(
            texttemplate='%{text}',
            textposition='outside',
            hovertemplate='<b>%{y}</b><br>Entregas: %{x}<extra></extra>'
        )
        
        fig_top_rotas.update_layout(
            xaxis_title="Quantidade de Entregas",
            yaxis_title="",
            height=500,
            showlegend=False,
            yaxis={'categoryorder': 'total ascending'}
        )
        
        st.plotly_chart(fig_top_rotas, use_container_width=True)
    
    with col_top2:
        st.subheader("💸 Top 10 Rotas por Custo")
        
        top_custos = fluxos.nlargest(10, 'Custo_Total').copy()
        top_custos['Rota'] = top_custos['Origem'] + ' → ' + top_custos['Destino']
        
        fig_top_custos = px.bar(
            top_custos,
            x='Custo_Total',
            y='Rota',
            orientation='h',
            color='Custo_Total',
            color_continuous_scale='Reds',
            text='Custo_Total',
            title="Rotas com Maior Custo Total"
        )
        
        fig_top_custos.update_traces(
            texttemplate='R$ %{text:,.0f}',
            textposition='outside',
            hovertemplate='<b>%{y}</b><br>Custo: R$ %{x:,.2f}<extra></extra>'
        )
        
        fig_top_custos.update_layout(
            xaxis_title="Custo Total (R$)",
            yaxis_title="",
            height=500,
            showlegend=False,
            yaxis={'categoryorder': 'total ascending'}
        )
        
        st.plotly_chart(fig_top_custos, use_container_width=True)
    
    st.markdown("---")
    
    # Análise de cidades
    col_cid1, col_cid2 = st.columns(2)
    
    with col_cid1:
        st.subheader("📤 Principais Cidades de Origem")
        
        origem_stats = df_filtrado.groupby('cidade_origem').agg({
            'pedido_id': 'count',
            'custo_transporte': 'sum'
        }).reset_index()
        origem_stats.columns = ['Cidade', 'Entregas', 'Custo_Total']
        origem_stats = origem_stats.sort_values('Entregas', ascending=False).head(10)
        
        fig_origem = px.treemap(
            origem_stats,
            path=['Cidade'],
            values='Entregas',
            color='Custo_Total',
            color_continuous_scale='RdYlGn_r',
            title="Volume de Saída por Cidade"
        )
        
        fig_origem.update_traces(
            texttemplate='<b>%{label}</b><br>%{value} entregas',
            hovertemplate='<b>%{label}</b><br>Entregas: %{value}<br>Custo: R$ %{color:,.2f}<extra></extra>'
        )
        
        fig_origem.update_layout(height=400)
        
        st.plotly_chart(fig_origem, use_container_width=True)
    
    with col_cid2:
        st.subheader("📥 Principais Cidades de Destino")
        
        destino_stats = df_filtrado.groupby('cidade_destino').agg({
            'pedido_id': 'count',
            'custo_transporte': 'sum'
        }).reset_index()
        destino_stats.columns = ['Cidade', 'Entregas', 'Custo_Total']
        destino_stats = destino_stats.sort_values('Entregas', ascending=False).head(10)
        
        fig_destino = px.treemap(
            destino_stats,
            path=['Cidade'],
            values='Entregas',
            color='Custo_Total',
            color_continuous_scale='RdYlGn_r',
            title="Volume de Chegada por Cidade"
        )
        
        fig_destino.update_traces(
            texttemplate='<b>%{label}</b><br>%{value} entregas',
            hovertemplate='<b>%{label}</b><br>Entregas: %{value}<br>Custo: R$ %{color:,.2f}<extra></extra>'
        )
        
        fig_destino.update_layout(height=400)
        
        st.plotly_chart(fig_destino, use_container_width=True)
    
    st.markdown("---")
    
    # Tabela de fluxos detalhada
    st.subheader("📊 Tabela Detalhada de Fluxos")
    
    fluxos_display = fluxos.copy()
    fluxos_display['Tempo_Medio'] = fluxos_display['Tempo_Medio'].round(1).astype(str) + ' dias'
    fluxos_display['Percentual_No_Prazo'] = fluxos_display['Percentual_No_Prazo'].round(1).astype(str) + '%'
    fluxos_display['Custo_Total'] = 'R$ ' + fluxos_display['Custo_Total'].apply(
        lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )
    
    fluxos_display = fluxos_display.rename(columns={
        'Origem': 'Origem',
        'Destino': 'Destino',
        'Quantidade_Entregas': 'Entregas',
        'Custo_Total': 'Custo Total',
        'Tempo_Medio': 'Tempo Médio',
        'Percentual_No_Prazo': '% no Prazo'
    })
    
    st.dataframe(fluxos_display.head(20), use_container_width=True, hide_index=True)
    
    st.caption(f"Mostrando as 20 principais rotas de {len(fluxos)} rotas totais")

# ============================================================================
# SEÇÃO: ANÁLISE DE CUSTOS
# ============================================================================
elif secao == "Análise de Custos":
    st.header("💰 Análise de Custos Logísticos")
    
    # Métricas gerais de custo
    col_custo1, col_custo2, col_custo3, col_custo4 = st.columns(4)
    
    custo_total = df_filtrado['custo_transporte'].sum()
    custo_medio = df_filtrado['custo_transporte'].mean()
    custo_minimo = df_filtrado['custo_transporte'].min()
    custo_maximo = df_filtrado['custo_transporte'].max()
    
    with col_custo1:
        st.metric(
            label="💵 Custo Total",
            value=f"R$ {custo_total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
    
    with col_custo2:
        st.metric(
            label="📊 Custo Médio",
            value=f"R$ {custo_medio:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
    
    with col_custo3:
        st.metric(
            label="⬇️ Custo Mínimo",
            value=f"R$ {custo_minimo:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
    
    with col_custo4:
        st.metric(
            label="⬆️ Custo Máximo",
            value=f"R$ {custo_maximo:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
    
    st.markdown("---")
    
    # Custos por região
    col_reg1, col_reg2 = st.columns(2)
    
    with col_reg1:
        st.subheader("📍 Custos por Cidade de Origem")
        
        custos_origem = df_filtrado.groupby('cidade_origem').agg({
            'custo_transporte': ['sum', 'mean', 'count']
        }).reset_index()
        custos_origem.columns = ['Cidade', 'Custo_Total', 'Custo_Medio', 'Quantidade']
        custos_origem = custos_origem.sort_values('Custo_Total', ascending=False).head(15)
        
        fig_custo_origem = px.bar(
            custos_origem,
            x='Cidade',
            y='Custo_Total',
            color='Custo_Medio',
            color_continuous_scale='Reds',
            text='Custo_Total',
            title="Top 15 Cidades de Origem por Custo Total"
        )
        
        fig_custo_origem.update_traces(
            texttemplate='R$ %{text:,.0f}',
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>Custo Total: R$ %{y:,.2f}<br>Entregas: %{customdata[0]}<extra></extra>',
            customdata=custos_origem[['Quantidade']]
        )
        
        fig_custo_origem.update_layout(
            xaxis_title="Cidade de Origem",
            yaxis_title="Custo Total (R$)",
            xaxis={'tickangle': -45},
            height=500,
            showlegend=False
        )
        
        st.plotly_chart(fig_custo_origem, use_container_width=True)
    
    with col_reg2:
        st.subheader("📍 Custos por Cidade de Destino")
        
        custos_destino = df_filtrado.groupby('cidade_destino').agg({
            'custo_transporte': ['sum', 'mean', 'count']
        }).reset_index()
        custos_destino.columns = ['Cidade', 'Custo_Total', 'Custo_Medio', 'Quantidade']
        custos_destino = custos_destino.sort_values('Custo_Total', ascending=False).head(15)
        
        fig_custo_destino = px.bar(
            custos_destino,
            x='Cidade',
            y='Custo_Total',
            color='Custo_Medio',
            color_continuous_scale='Blues',
            text='Custo_Total',
            title="Top 15 Cidades de Destino por Custo Total"
        )
        
        fig_custo_destino.update_traces(
            texttemplate='R$ %{text:,.0f}',
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>Custo Total: R$ %{y:,.2f}<br>Entregas: %{customdata[0]}<extra></extra>',
            customdata=custos_destino[['Quantidade']]
        )
        
        fig_custo_destino.update_layout(
            xaxis_title="Cidade de Destino",
            yaxis_title="Custo Total (R$)",
            xaxis={'tickangle': -45},
            height=500,
            showlegend=False
        )
        
        st.plotly_chart(fig_custo_destino, use_container_width=True)
    
    st.markdown("---")
    
    # Distribuição de custos
    col_dist1, col_dist2 = st.columns(2)
    
    with col_dist1:
        st.subheader("📊 Distribuição de Custos de Transporte")
        
        fig_hist = px.histogram(
            df_filtrado,
            x='custo_transporte',
            nbins=30,
            title="Frequência de Custos",
            color_discrete_sequence=['#636EFA']
        )
        
        fig_hist.update_traces(
            hovertemplate='Custo: R$ %{x:,.2f}<br>Frequência: %{y}<extra></extra>'
        )
        
        fig_hist.update_layout(
            xaxis_title="Custo de Transporte (R$)",
            yaxis_title="Frequência",
            height=400
        )
        
        st.plotly_chart(fig_hist, use_container_width=True)
    
    with col_dist2:
        st.subheader("📦 Custo Médio por Transportadora")
        
        custo_transp = df_filtrado.groupby('transportadora')['custo_transporte'].mean().reset_index()
        custo_transp = custo_transp.sort_values('custo_transporte', ascending=False)
        
        fig_custo_transp = px.bar(
            custo_transp,
            x='transportadora',
            y='custo_transporte',
            color='custo_transporte',
            color_continuous_scale='Greens',
            text='custo_transporte',
            title="Comparação de Custo Médio"
        )
        
        fig_custo_transp.update_traces(
            texttemplate='R$ %{text:,.2f}',
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>Custo Médio: R$ %{y:,.2f}<extra></extra>'
        )
        
        fig_custo_transp.update_layout(
            xaxis_title="Transportadora",
            yaxis_title="Custo Médio (R$)",
            height=400,
            showlegend=False
        )
        
        st.plotly_chart(fig_custo_transp, use_container_width=True)
    
    st.markdown("---")
    
    # Análise de custo vs prazo
    st.subheader("⚖️ Relação entre Custo e Tempo de Entrega")
    
    col_viz1, col_viz2 = st.columns([3, 1])
    
    with col_viz1:
        tipo_viz = st.radio(
            "Tipo de Visualização:",
            options=["Média Agregada", "Todos os Pontos", "Box Plot"],
            horizontal=True,
            help="Escolha como visualizar a relação entre custo e tempo"
        )
    
    with col_viz2:
        if tipo_viz == "Todos os Pontos":
            opacidade = st.slider("Opacidade:", 0.1, 1.0, 0.3, 0.1)
    
    if tipo_viz == "Média Agregada":
        # Agregar dados por tempo de entrega e transportadora
        custo_tempo = df_filtrado.groupby(['prazo_real_dias', 'transportadora']).agg({
            'custo_transporte': ['mean', 'count'],
            'pedido_id': 'count'
        }).reset_index()
        custo_tempo.columns = ['prazo_real_dias', 'transportadora', 'custo_medio', 'count', 'quantidade']
        
        fig_relacao = px.line(
            custo_tempo,
            x='prazo_real_dias',
            y='custo_medio',
            color='transportadora',
            markers=True,
            title="Custo Médio de Transporte vs Tempo de Entrega (por Transportadora)",
            hover_data={'quantidade': True, 'custo_medio': ':.2f', 'prazo_real_dias': True}
        )
        
        fig_relacao.update_traces(
            marker=dict(size=10),
            line=dict(width=3),
            hovertemplate='<b>%{fullData.name}</b><br>' +
                         'Tempo: %{x} dias<br>' +
                         'Custo Médio: R$ %{y:,.2f}<br>' +
                         'Entregas: %{customdata[0]}<extra></extra>'
        )
        
        fig_relacao.update_layout(
            xaxis_title="Tempo de Entrega (dias)",
            yaxis_title="Custo Médio de Transporte (R$)",
            height=500,
            legend_title="Transportadora",
            hovermode='x unified'
        )
        
        st.plotly_chart(fig_relacao, use_container_width=True)
        
        col_stat1, col_stat2, col_stat3 = st.columns(3)
        
        with col_stat1:
            correlacao = df_filtrado['prazo_real_dias'].corr(df_filtrado['custo_transporte'])
            st.metric(
                "Correlação Tempo vs Custo",
                f"{correlacao:.3f}",
                help="Valores próximos de 1 indicam correlação positiva forte"
            )
        
        with col_stat2:
            entregas_rapidas = df_filtrado[df_filtrado['prazo_real_dias'] <= 3]['custo_transporte'].mean()
            st.metric(
                "Custo Médio (≤ 3 dias)",
                f"R$ {entregas_rapidas:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            )
        
        with col_stat3:
            entregas_lentas = df_filtrado[df_filtrado['prazo_real_dias'] >= 8]['custo_transporte'].mean()
            st.metric(
                "Custo Médio (≥ 8 dias)",
                f"R$ {entregas_lentas:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            )
    
    elif tipo_viz == "Todos os Pontos":
        fig_scatter = px.scatter(
            df_filtrado,
            x='prazo_real_dias',
            y='custo_transporte',
            color='transportadora',
            hover_data=['cidade_origem', 'cidade_destino', 'status_entrega'],
            title="Distribuição de Custos por Tempo de Entrega",
            opacity=opacidade
        )
        
        fig_scatter.update_traces(
            marker=dict(size=6),
            hovertemplate='<b>Transportadora:</b> %{fullData.name}<br>' +
                         '<b>Tempo:</b> %{x} dias<br>' +
                         '<b>Custo:</b> R$ %{y:,.2f}<br>' +
                         '<b>Origem:</b> %{customdata[0]}<br>' +
                         '<b>Destino:</b> %{customdata[1]}<br>' +
                         '<b>Status:</b> %{customdata[2]}<extra></extra>'
        )
        
        fig_scatter.update_layout(
            xaxis_title="Tempo de Entrega (dias)",
            yaxis_title="Custo de Transporte (R$)",
            height=500,
            legend_title="Transportadora"
        )
        
        st.plotly_chart(fig_scatter, use_container_width=True)
        
        st.info(f"📊 Mostrando {len(df_filtrado):,} entregas individuais. Use a opção 'Média Agregada' para melhor visualização de tendências.")
    
    else:
        fig_box = px.box(
            df_filtrado,
            x='prazo_real_dias',
            y='custo_transporte',
            color='transportadora',
            title="Distribuição de Custos por Tempo de Entrega (Box Plot)",
            hover_data=['cidade_origem', 'cidade_destino']
        )
        
        fig_box.update_layout(
            xaxis_title="Tempo de Entrega (dias)",
            yaxis_title="Custo de Transporte (R$)",
            height=500,
            legend_title="Transportadora"
        )
        
        st.plotly_chart(fig_box, use_container_width=True)
        
        st.info("📦 Box Plot mostra a mediana (linha central), quartis (caixa) e outliers (pontos) para cada tempo de entrega.")
    
    st.markdown("---")
    
    st.subheader("🎯 Oportunidades de Otimização de Custos")
    
    # Identificar rotas com custos acima da média
    custo_medio_geral = df_filtrado['custo_transporte'].mean()
    rotas_caras = df_filtrado[df_filtrado['custo_transporte'] > custo_medio_geral].groupby(
        ['cidade_origem', 'cidade_destino', 'transportadora']
    ).agg({
        'custo_transporte': ['mean', 'count', 'sum'],
        'prazo_real_dias': 'mean'
    }).reset_index()
    
    rotas_caras.columns = ['Origem', 'Destino', 'Transportadora', 'Custo_Medio', 
                            'Quantidade', 'Custo_Total', 'Tempo_Medio']
    rotas_caras = rotas_caras.sort_values('Custo_Total', ascending=False).head(15)
    
    rotas_caras_display = rotas_caras.copy()
    rotas_caras_display['Custo_Medio'] = 'R$ ' + rotas_caras_display['Custo_Medio'].apply(
        lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )
    rotas_caras_display['Custo_Total'] = 'R$ ' + rotas_caras_display['Custo_Total'].apply(
        lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )
    rotas_caras_display['Tempo_Medio'] = rotas_caras_display['Tempo_Medio'].round(1).astype(str) + ' dias'
    rotas_caras_display['Potencial_Economia'] = 'R$ ' + (
        (rotas_caras['Custo_Medio'] - custo_medio_geral) * rotas_caras['Quantidade']
    ).apply(lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    
    rotas_caras_display = rotas_caras_display.rename(columns={
        'Origem': 'Origem',
        'Destino': 'Destino',
        'Transportadora': 'Transportadora',
        'Custo_Medio': 'Custo Médio',
        'Quantidade': 'Entregas',
        'Custo_Total': 'Custo Total',
        'Tempo_Medio': 'Tempo Médio',
        'Potencial_Economia': 'Potencial de Economia'
    })
    
    st.info("💡 **Rotas com custos acima da média:** Considere negociar com transportadoras ou buscar alternativas.")
    st.dataframe(rotas_caras_display, use_container_width=True, hide_index=True)

# ============================================================================
# SEÇÃO: TABELA DE ENTREGAS
# ============================================================================
elif secao == "Tabela de Entregas":
    st.header("📋 Tabela Detalhada de Entregas")
    
    col_opt1, col_opt2, col_opt3 = st.columns(3)
    
    with col_opt1:
        ordenar_por = st.selectbox(
            "Ordenar por:",
            options=['data_pedido', 'data_entrega', 'custo_transporte', 
                    'prazo_real_dias', 'transportadora'],
            format_func=lambda x: {
                'data_pedido': 'Data do Pedido',
                'data_entrega': 'Data de Entrega',
                'custo_transporte': 'Custo',
                'prazo_real_dias': 'Prazo Real',
                'transportadora': 'Transportadora'
            }[x]
        )
    
    with col_opt2:
        ordem = st.radio(
            "Ordem:",
            options=['Crescente', 'Decrescente'],
            horizontal=True
        )
    
    with col_opt3:
        registros_por_pagina = st.selectbox(
            "Registros por página:",
            options=[10, 25, 50, 100],
            index=1
        )
    
    # Preparar dados para exibição
    df_tabela = df_filtrado.copy()
    df_tabela = df_tabela.sort_values(
        ordenar_por, 
        ascending=(ordem == 'Crescente')
    )
    
    # Formatar colunas
    df_tabela['data_pedido'] = df_tabela['data_pedido'].dt.strftime('%d/%m/%Y')
    df_tabela['data_entrega'] = df_tabela['data_entrega'].dt.strftime('%d/%m/%Y')
    df_tabela['custo_transporte'] = 'R$ ' + df_tabela['custo_transporte'].apply(
        lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )
    df_tabela['Status_Visual'] = df_tabela.apply(
        lambda row: f"{'✅' if row['no_prazo'] else '⚠️'} {row['status_entrega']}", 
        axis=1
    )
    
    # Selecionar colunas para exibição
    colunas_exibir = [
        'pedido_id', 'data_pedido', 'data_entrega', 'transportadora',
        'cidade_origem', 'cidade_destino', 'prazo_estimado_dias',
        'prazo_real_dias', 'atraso_dias', 'custo_transporte', 'Status_Visual'
    ]
    
    df_exibir = df_tabela[colunas_exibir].copy()
    df_exibir = df_exibir.rename(columns={
        'pedido_id': 'ID Pedido',
        'data_pedido': 'Data Pedido',
        'data_entrega': 'Data Entrega',
        'transportadora': 'Transportadora',
        'cidade_origem': 'Origem',
        'cidade_destino': 'Destino',
        'prazo_estimado_dias': 'Prazo Est.',
        'prazo_real_dias': 'Prazo Real',
        'atraso_dias': 'Atraso',
        'custo_transporte': 'Custo',
        'Status_Visual': 'Status'
    })
    
    # Paginação
    total_registros = len(df_exibir)
    total_paginas = (total_registros - 1) // registros_por_pagina + 1
    
    col_pag1, col_pag2, col_pag3 = st.columns([2, 1, 2])
    
    with col_pag2:
        pagina_atual = st.number_input(
            f"Página (de {total_paginas}):",
            min_value=1,
            max_value=total_paginas,
            value=1,
            step=1
        )
    
    inicio = (pagina_atual - 1) * registros_por_pagina
    fim = min(inicio + registros_por_pagina, total_registros)
    
    # tabela
    st.dataframe(
        df_exibir.iloc[inicio:fim],
        use_container_width=True,
        hide_index=True
    )
    
    st.caption(f"Mostrando registros {inicio + 1} a {fim} de {total_registros} registros totais")
    
    st.markdown("---")