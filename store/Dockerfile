FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY store/Northstar.Store.csproj store/
RUN dotnet restore store/Northstar.Store.csproj
COPY store/ store/
COPY db/ db/
COPY policies/ policies/
RUN dotnet publish store/Northstar.Store.csproj --no-restore -c Release -o /out /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
RUN mkdir -p /data && chown "$APP_UID" /data
COPY --from=build /out/ ./
ARG PARCEL_MARKET_BUILD_ID
ENV PARCEL_MARKET_BUILD_ID=$PARCEL_MARKET_BUILD_ID
ENV ASPNETCORE_HTTP_PORTS=8080 Store__DataPath=/data/store.db
USER $APP_UID
EXPOSE 8080
ENTRYPOINT ["dotnet", "Northstar.Store.dll"]
